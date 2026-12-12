import json
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field, StrictInt

from ..admin_content import content_items
from ..attribution import Attribution
from ..database import transaction
from ..personal_projects import Interest, preview_project, publish_project, save_interest
from ..studio_candidate_pool import prepare_interest
from .auth import MUTATION_ERRORS, UNAUTHORIZED, Learner, SessionToken, current_learner, mutation, require_token


router = APIRouter(prefix="/api/placement", responses={
    **UNAUTHORIZED, 503: {"description": "Database unavailable"},
})
UNKNOWN_ANSWER = -1


class PlacementQuestion(BaseModel):
    id: str
    prompt: str
    choices: list[str]
    attribution: Attribution | None = None
    level: str | None = None
    code: str | None = None


class PlacementForm(BaseModel):
    version: int
    title: str
    isSample: bool
    questions: list[PlacementQuestion]


class PlacementSubmission(BaseModel):
    model_config = ConfigDict(extra="forbid")
    interest: Interest = None
    version: StrictInt = Field(ge=1, le=4294967295)
    answers: dict[
        Annotated[str, Field(min_length=1, max_length=64)],
        Annotated[StrictInt, Field(ge=UNKNOWN_ANSWER)],
    ] = Field(min_length=1, max_length=100,
              description="One answer per question ID. Use a zero-based choice index or -1 for 'I don't know' (zero points).")
    submissionKey: UUID


class PlacementResult(BaseModel):
    score: int
    maxScore: int
    level: Literal["beginner", "basic", "intermediate"]
    projectSlug: str
    projectVersion: int
    formVersion: int


def _lock_learner(cursor, digest: str) -> Learner:
    # READ COMMITTED avoids locking gaps for other learners' missing assignments.
    cursor.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")
    return current_learner(cursor, digest, lock=True)


@router.get("", response_model_exclude_none=True, responses={404: {"description": "No active placement form"}})
def active_form(token: SessionToken) -> PlacementForm:
    digest = require_token(token)
    with transaction() as cursor:
        learner = _lock_learner(cursor, digest)
        if learner.slug is None:
            cursor.execute(
                """
                SELECT COALESCE(d.issued_json, f.document) FROM placement_drafts AS d
                JOIN placement_forms AS f ON f.version = d.form_version
                WHERE d.user_id = %s
                """,
                (learner.id,),
            )
            draft = cursor.fetchone()
            if draft:
                return PlacementForm.model_validate_json(draft[0])
        cursor.execute(
            """
            SELECT f.document FROM active_placement AS a
            JOIN placement_forms AS f ON f.version = a.version
            WHERE a.singleton = 1
            """
        )
        row = cursor.fetchone()
        if row is None:
            raise HTTPException(404, "No active placement form.")
        document = _edited_form(cursor, json.loads(row[0]))
        form = PlacementForm.model_validate(document)
        if learner.slug is None:
            cursor.execute(
                "INSERT INTO placement_drafts(user_id, form_version, issued_json) VALUES (%s, %s, %s)",
                (learner.id, form.version, json.dumps(document, ensure_ascii=False)),
            )
    return form


def _edited_form(cursor, form):
    """Pin both stem and answer key. Scale score thresholds if the question count changed."""
    original = {q["id"]: q for q in form["questions"]}
    defaults = [dict(id=key, question=q["prompt"], options=q["choices"], answer=q["correctIndex"],
                     level="하중상"[min(i, 2)]) for i, (key, q) in enumerate(original.items())]
    items = content_items(cursor, "placement", defaults)
    if not items or len(items) > 100:
        raise HTTPException(409, "수준 테스트 문항을 확인하고 있어요.")
    form["questions"] = [{**original.get(q["id"], {}), "id": q["id"], "prompt": q["question"],
                          "choices": q["options"], "correctIndex": q["answer"],
                          "level": q.get("level"), "code": q.get("code")} for q in items]
    ceiling = len(items)
    for band in sorted(form["bands"], key=lambda b: b["minScore"], reverse=True):
        scaled = (band["minScore"] * len(items) + len(original) - 1) // len(original)
        band["minScore"] = min(ceiling, scaled) if len(items) >= 2 else scaled
        ceiling = band["minScore"] - 1
    return form


def _grade(form: dict, answers: dict[str, int], active_form: dict | None = None) -> PlacementResult:
    questions = form["questions"]
    if answers.keys() != {q["id"] for q in questions}:
        raise HTTPException(422, "Answer each question on this form exactly once.")
    score = 0
    for question in questions:
        index = answers[question["id"]]
        if index == UNKNOWN_ANSWER:
            continue
        if not 0 <= index < len(question["choices"]):
            raise HTTPException(422, "Choice index is out of range.")
        score += int(index == question["correctIndex"])
    band = max(
        (rule for rule in form["bands"] if rule["minScore"] <= score),
        key=lambda rule: (rule["minScore"], rule["level"] == "intermediate"),
    )
    earned_level = band["level"]
    # A learner may finish a saved sample diagnosis after the licensed release.
    # Grade the issued questions; start their first project in the earned band.
    if form["isSample"] and active_form and not active_form["isSample"]:
        band = next(current for current in active_form["bands"] if current["level"] == earned_level)
    return PlacementResult(
        score=score, maxScore=len(questions), level=earned_level,
        projectSlug=band["projectSlug"], projectVersion=band["projectVersion"],
        formVersion=form["version"],
    )


@router.post(
    "/attempts", dependencies=mutation,
    responses=MUTATION_ERRORS | {
        404: {"description": "Placement form version not found"},
        409: {"description": "Learner already placed or placement form version unavailable to learner"},
    },
)
def submit_placement(body: PlacementSubmission, token: SessionToken) -> PlacementResult:
    digest = require_token(token)
    key = str(body.submissionKey)
    with transaction() as cursor:
        learner = _lock_learner(cursor, digest)
        cursor.execute(
            """
            SELECT r.form_version, r.score, r.level, r.project_slug, r.project_version, r.submission_key,
                   r.answers_json, ip.interest
            FROM placement_results AS r
            LEFT JOIN interest_projects AS ip ON (ip.user_id, ip.project_slug, ip.version)
                                                = (r.user_id, r.project_slug, r.project_version)
            WHERE r.user_id = %s
            """,
            (learner.id,),
        )
        previous = cursor.fetchone()
        if previous:
            version, score, level, slug, project_version, prior_key, recorded, original_interest = previous
            prior_answers = json.loads(recorded)
            if ((prior_key, version, prior_answers) != (key, body.version, body.answers)
                    or "interest" in body.model_fields_set and body.interest != original_interest):
                raise HTTPException(409, "Placement already completed.")
            return PlacementResult(
                score=score, maxScore=len(prior_answers), level=level, projectSlug=slug,
                projectVersion=project_version, formVersion=version,
            )
        if learner.slug is not None:
            raise HTTPException(409, "Learner already has an assigned project.")

        cursor.execute(
            """
            SELECT COALESCE(d.issued_json, f.document), COALESCE(
                d.form_version,
                a.version
            ), newer.document, i.interest, d.form_version
            FROM placement_forms AS f
            LEFT JOIN placement_drafts d ON d.user_id=%s
            LEFT JOIN user_project_interests i ON i.user_id=%s
            LEFT JOIN active_placement AS a ON a.singleton = 1
            LEFT JOIN placement_forms AS newer ON newer.version = a.version AND newer.version <> f.version
            WHERE f.version = %s
            """,
            (learner.id, learner.id, body.version),
        )
        row = cursor.fetchone()
        if row is None:
            raise HTTPException(404, "Placement form version not found.")
        if body.version != row[1]:
            raise HTTPException(409, "Submit the placement form issued to this learner.")
        issued = json.loads(row[0])
        if row[4] is None:
            issued = _edited_form(cursor, issued)
        result = _grade(issued, body.answers, json.loads(row[2]) if row[2] else None)
        interest = row[3]
        if "interest" in body.model_fields_set:
            interest = body.interest
            if interest != row[3]:
                save_interest(cursor, learner.id, interest)
                prepare_interest(cursor, learner.id, interest)
        if interest:
            level = "INTERMEDIATE" if result.level == "intermediate" else "BEGINNER"
            plan = preview_project(cursor, learner.id, interest, level)
            if plan:
                publish_project(cursor, learner.id, plan)
                result.projectSlug = plan.document["slug"]
                result.projectVersion = plan.document["version"]
        cursor.execute(
            "INSERT INTO assignments(user_id, project_slug, version) VALUES (%s, %s, %s)",
            (learner.id, result.projectSlug, result.projectVersion),
        )
        cursor.execute(
            """
            INSERT INTO placement_results(
                user_id, form_version, score, level, project_slug, project_version, submission_key, answers_json
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                learner.id, result.formVersion, result.score, result.level, result.projectSlug,
                result.projectVersion, key, json.dumps(body.answers),
            ),
        )
        cursor.execute("DELETE FROM placement_drafts WHERE user_id = %s", (learner.id,))
    return result
