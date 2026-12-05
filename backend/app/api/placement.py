import json
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field, StrictInt

from ..database import transaction
from .auth import MUTATION_ERRORS, UNAUTHORIZED, Learner, SessionToken, current_learner, mutation, require_token


router = APIRouter(prefix="/api/placement", responses={
    **UNAUTHORIZED, 503: {"description": "Database unavailable"},
})


class PlacementQuestion(BaseModel):
    id: str
    prompt: str
    choices: list[str]


class PlacementForm(BaseModel):
    version: int
    title: str
    isSample: bool
    questions: list[PlacementQuestion]


class PlacementSubmission(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version: StrictInt = Field(ge=1, le=4294967295)
    answers: dict[
        Annotated[str, Field(min_length=1, max_length=64)],
        Annotated[StrictInt, Field(ge=0)],
    ] = Field(min_length=1, max_length=100)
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


@router.get("", responses={404: {"description": "No active placement form"}})
def active_form(token: SessionToken) -> PlacementForm:
    digest = require_token(token)
    with transaction() as cursor:
        learner = _lock_learner(cursor, digest)
        if learner.slug is None:
            cursor.execute(
                """
                SELECT f.document FROM placement_drafts AS d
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
        form = PlacementForm.model_validate_json(row[0])
        if learner.slug is None:
            cursor.execute(
                "INSERT INTO placement_drafts(user_id, form_version) VALUES (%s, %s)",
                (learner.id, form.version),
            )
    return form


def _grade(form: dict, answers: dict[str, int]) -> PlacementResult:
    questions = form["questions"]
    if answers.keys() != {q["id"] for q in questions}:
        raise HTTPException(422, "Answer each question on this form exactly once.")
    score = 0
    for question in questions:
        index = answers[question["id"]]
        if index >= len(question["choices"]):
            raise HTTPException(422, "Choice index is out of range.")
        score += int(index == question["correctIndex"])
    band = max(
        (rule for rule in form["bands"] if rule["minScore"] <= score),
        key=lambda rule: rule["minScore"],
    )
    return PlacementResult(
        score=score, maxScore=len(questions), level=band["level"],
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
            SELECT form_version, score, level, project_slug, project_version, submission_key, answers_json
            FROM placement_results WHERE user_id = %s
            """,
            (learner.id,),
        )
        previous = cursor.fetchone()
        if previous:
            version, score, level, slug, project_version, prior_key, recorded = previous
            prior_answers = json.loads(recorded)
            if (prior_key, version, prior_answers) != (key, body.version, body.answers):
                raise HTTPException(409, "Placement already completed.")
            return PlacementResult(
                score=score, maxScore=len(prior_answers), level=level, projectSlug=slug,
                projectVersion=project_version, formVersion=version,
            )
        if learner.slug is not None:
            raise HTTPException(409, "Learner already has an assigned project.")

        cursor.execute(
            """
            SELECT f.document, COALESCE(
                (SELECT form_version FROM placement_drafts WHERE user_id = %s),
                (SELECT version FROM active_placement WHERE singleton = 1)
            )
            FROM placement_forms AS f WHERE f.version = %s
            """,
            (learner.id, body.version),
        )
        row = cursor.fetchone()
        if row is None:
            raise HTTPException(404, "Placement form version not found.")
        if body.version != row[1]:
            raise HTTPException(409, "Submit the placement form issued to this learner.")
        result = _grade(json.loads(row[0]), body.answers)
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
