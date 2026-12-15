"""Authenticated, persisted function exercises from the department coursework service."""

from dataclasses import dataclass
from functools import partial
from hashlib import sha256
import json
import logging
import os
import re
from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, ConfigDict, Field, StrictInt, field_validator
from starlette.concurrency import run_in_threadpool

from .. import coursework_store, study
from ..coursework_store import enabled as _live_enabled
from ..concept_catalog import coursework_concept_names
from ..database import DatabaseUnavailable, transaction
from ..integrations import coursework_ai, coursework_cpython
from ..learning_hints import assignment_hints
from .auth import MUTATION_ERRORS, UNAUTHORIZED, Learner, SessionToken, current_learner, mutation, require_token


router = APIRouter(prefix="/api/coursework", responses=UNAUTHORIZED | {
    503: {"description": "Database or coursework service unavailable"},
})
BUSY = {409: {"description": "Another request is in progress"}}
# Up to two generation calls, a rubric call and bounded local validation.
GENERATION_LEASE_SECONDS = 390 + 3 * coursework_ai.QUEUE_SECONDS
# Two department requests of up to 120s, plus time to run tests and commit the grade.
GRADING_LEASE_SECONDS = 270 + 2 * coursework_ai.QUEUE_SECONDS
# The host runner can add two bounded requests to either path.
CPYTHON_GENERATION_LEASE_SECONDS = GENERATION_LEASE_SECONDS + 60
CPYTHON_GRADING_LEASE_SECONDS = GRADING_LEASE_SECONDS + 65
log = logging.getLogger("uvicorn.error")
FOCUS_MAX = 3
FOCUS_BASE = ("조건문", "반복문", "리스트", "문자열", "딕셔너리", "집합", "함수", "정렬", "누적 계산", "산술 연산")


def _log_failure(error):
    stage, _, reason = str(error).partition(": ")
    if stage not in {"coursework", "generate", "rubric", "grade"}:
        stage = "coursework"
    safe_reasons = coursework_ai.UPSTREAM_ERRORS | {
        "invalid_request", "invalid_response", "network_error", "unconfigured",
        "unusable_tests", "unsupported_submission", "fake_provider", "concept_mismatch", "unknown_concept",
        "runner_unavailable", "queue_timeout",
    }
    if reason not in safe_reasons and not re.fullmatch(r"http_[345][0-9]{2}", reason):
        reason = "unknown_error"
    log.warning("Coursework failure stage=%s reason=%s", stage, reason)


class GenerateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    concept: str = Field(min_length=1, max_length=255)


class CourseworkConcepts(BaseModel):
    concepts: list[str]


class FocusSelection(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    learner_id: StrictInt = Field(gt=0)
    concepts: list[Annotated[str, Field(min_length=1, max_length=255)]] = Field(max_length=FOCUS_MAX)

    @field_validator("concepts")
    @classmethod
    def validate_concepts(cls, values):
        if len(set(values)) != len(values):
            raise ValueError("Each concept may appear only once.")
        for value in values:
            value.encode("utf-8")
        return values


class FocusConcepts(BaseModel):
    learner_id: int
    initialized: bool
    concepts: list[str]
    basic_concepts: tuple[str, ...] = FOCUS_BASE


class CodeSubmission(BaseModel):
    model_config = ConfigDict(extra="forbid")
    code: str = Field(min_length=1, max_length=8000, repr=False)

    @field_validator("code")
    @classmethod
    def validate_code(cls, value):
        if not value.strip():
            raise ValueError("Enter code.")
        value.encode("utf-8")
        return value


class Criterion(BaseModel):
    item: str
    points: int
    max_points: int
    reason: str


class Correction(BaseModel):
    line: int | None
    reason: str


class Requirement(BaseModel):
    text: str
    met: bool


class CourseworkGrade(BaseModel):
    score: int = Field(ge=0, le=100)
    verdict: Literal["정답", "오류", "의도와 다름"]
    feedback: str
    criteria: list[Criterion] = Field(default_factory=list)
    wrong_lines: list[Correction] = Field(default_factory=list)
    better_approach: str = ""
    missing_concepts: list[str] = Field(default_factory=list)
    requirements: list[Requirement] = Field(default_factory=list)

    @classmethod
    def public(cls, grade):
        # Explicit whitelist excludes reference/fixed code, hidden tests and provider metadata.
        criteria = [Criterion(item=r["item"], points=r["earned"], max_points=r["max"], reason=r["reason"])
                    for r in grade.get("items", []) if isinstance(r, dict)
                    and {"item", "earned", "max", "reason"} <= r.keys()]
        errors = [Correction(line=r["line"] if type(r.get("line")) is int and r["line"] > 0 else None,
                             reason=r["explanation"]) for r in grade.get("errors", [])
                  if isinstance(r, dict) and isinstance(r.get("explanation"), str)]
        advice = [r["explanation"] for r in grade.get("improvements", [])
                  if isinstance(r, dict) and isinstance(r.get("explanation"), str)]
        concepts = [r["concept"] for r in grade.get("concepts_to_review", [])
                    if isinstance(r, dict) and isinstance(r.get("concept"), str)]
        requirements = [Requirement(text=r["text"], met=r["met"]) for r in grade.get("requirements", [])
                        if isinstance(r, dict) and isinstance(r.get("text"), str) and type(r.get("met")) is bool]
        evidence = grade.get("run_result")
        if not requirements and isinstance(evidence, dict) and evidence.get("total"):
            requirements = [Requirement(text="제출한 함수가 모든 실행 테스트를 통과한다",
                                        met=evidence.get("passed") == evidence["total"])]
        return cls(score=grade["score"], verdict=grade["verdict"], feedback=grade["feedback"],
                   criteria=criteria, wrong_lines=errors, better_approach="\n".join(advice),
                   missing_concepts=list(dict.fromkeys(concepts)), requirements=requirements)


class CourseworkAssignment(BaseModel):
    id: UUID
    concept: str
    title: str
    story: str
    intent: str
    signature: str
    starter_code: str
    hints: list[str]
    status: Literal["ready", "grading", "retryable", "graded"]
    submission_code: str | None
    grade: CourseworkGrade | None


class CourseworkCurrent(BaseModel):
    assignment: CourseworkAssignment | None


@dataclass
class StoredAssignment:
    id: str
    snapshot: dict | None
    generating: bool
    code: str | None
    grading: bool
    grade: dict | None

    def public(self):
        problem = self.snapshot["problem"]
        status = "ready"
        if self.grade is not None:
            status = "graded"
        elif self.code is not None:
            status = "grading" if self.grading else "retryable"
        return CourseworkCurrent(assignment=CourseworkAssignment(
            id=self.id, concept=problem["concept"], title=problem["title"], story=problem["story"], intent=problem["intent"],
            signature=problem["signature"], starter_code=self.snapshot["starter_code"],
            hints=assignment_hints(self.snapshot), status=status, submission_code=self.code,
            grade=CourseworkGrade.public(self.grade) if self.grade is not None else None,
        ))


def _read(cursor, user_id, *, key=None, published=True):
    if _live_enabled():
        row = coursework_store.read(cursor, user_id, key=key, published=published)
        return StoredAssignment(*row) if row is not None else None
    filters = ["a.user_id=%s"]
    params = [user_id]
    if key is not None:
        filters.append("a.id=%s")
        params.append(key)
    if published:
        filters.append("a.snapshot_json IS NOT NULL")
    cursor.execute(f"""
        SELECT a.id, a.snapshot_json, a.lease_until > UTC_TIMESTAMP(6),
               s.code, s.lease_until > UTC_TIMESTAMP(6), s.grade_json
        FROM coursework_assignments a LEFT JOIN coursework_submissions s
            ON s.assignment_id=a.id AND s.code_hash=a.latest_code_hash
        WHERE {' AND '.join(filters)} ORDER BY a.created_at DESC, a.id DESC LIMIT 1
    """, params)
    row = cursor.fetchone()
    if row is None:
        return None
    key, snapshot, generating, code, grading, grade = row
    return StoredAssignment(key, json.loads(snapshot) if snapshot else None, bool(generating),
                            code, bool(grading), json.loads(grade) if grade else None)


def _rehearsal_archive_enabled():
    return os.getenv("CODEGANG_COURSEWORK_REHEARSAL") == "1"


def _archived_assignment(digest, key=None, replay=None):
    # This frozen import has no live grading worker. Read the normalized v1.2
    # records using the original learner and assignment identities.
    with transaction() as cursor:
        user = current_learner(cursor, digest)
        where = "m.legacy_user_id=%s"
        params = [user.id]
        if key is not None:
            where += " AND m.assignment_id=%s"
            params.append(key)
        cursor.execute(f"""
            SELECT m.assignment_id, j.topic, j.title, p.question, p.intent,
                   p.function_signature, p.code_template, a.submitted_answer,
                   CASE WHEN a.status='GRADING' AND COALESCE(s.lease_until > UTC_TIMESTAMP(6),0)=0
                        THEN 'FAILED' ELSE a.status END,
                   a.score, a.verdict, a.feedback, j.prompt_input
            FROM coursework_rehearsal.migration_assignments m
            JOIN coursework_rehearsal.migration_users u ON u.legacy_user_id=m.legacy_user_id
            JOIN codegang.projects j ON j.project_id=m.project_id AND j.created_for=u.user_id
            JOIN codegang.problems p ON p.problem_id=m.problem_id AND p.project_id=j.project_id
            LEFT JOIN coursework_rehearsal.migration_submissions s
                ON s.assignment_id=m.assignment_id AND s.code_hash=m.latest_code_hash
            LEFT JOIN codegang.problem_attempts a
                ON a.attempt_id=s.attempt_id AND a.user_id=u.user_id AND a.problem_id=p.problem_id
            WHERE {where} ORDER BY m.created_at DESC, m.assignment_id DESC LIMIT 1
        """, params)
        row = cursor.fetchone()
        earlier = None
        if row is not None and replay is not None and row[7] != replay:
            cursor.execute("""
                SELECT a.submitted_answer, a.score, a.verdict, a.feedback
                FROM coursework_rehearsal.migration_submissions s
                JOIN coursework_rehearsal.migration_assignments m ON m.assignment_id=s.assignment_id
                JOIN coursework_rehearsal.migration_users u ON u.legacy_user_id=m.legacy_user_id
                JOIN codegang.problem_attempts a
                    ON a.attempt_id=s.attempt_id AND a.user_id=u.user_id AND a.problem_id=m.problem_id
                WHERE m.assignment_id=%s AND m.legacy_user_id=%s AND s.code_hash=%s AND a.status='GRADED'
            """, (key, user.id, sha256(replay.encode("utf-8")).digest()))
            earlier = cursor.fetchone()
    if row is None:
        if key is not None:
            raise HTTPException(404, "Assignment not found.")
        return CourseworkCurrent(assignment=None)
    assignment_id, concept, title, story, intent, signature, starter, code, status, score, verdict, feedback, raw = row
    if earlier:
        code, score, verdict, feedback = earlier
        status = "GRADED"
    grade = None
    if status == "GRADED":
        verdicts = {"CORRECT": "정답", "WRONG": "오류", "OFF_INTENT": "의도와 다름"}
        grade = CourseworkGrade(score=score, verdict=verdicts[verdict], feedback=feedback)
    if replay is not None and (grade is None or code != replay):
        raise HTTPException(409, "Only a previously graded answer can be replayed in this frozen rehearsal.")
    return CourseworkCurrent(assignment=CourseworkAssignment(
        id=assignment_id, concept=concept, title=title, story=story, intent=intent, signature=signature,
        starter_code=starter, hints=assignment_hints(json.loads(raw) if raw else {}),
        status={None: "ready", "GRADING": "grading", "FAILED": "retryable", "GRADED": "graded"}[status],
        submission_code=code, grade=grade,
    ))


@router.get("/current")
def current(token: SessionToken, response: Response) -> CourseworkCurrent:
    digest = require_token(token)
    if _rehearsal_archive_enabled():
        result = _archived_assignment(digest)
        response.headers["X-Coursework-Source"] = "codegang-v1.2"
        return result
    with transaction() as cursor:
        user = current_learner(cursor, digest)
        row = _read(cursor, user.id)
        if _live_enabled():
            response.headers["X-Coursework-Source"] = "codegang-v1.2"
        return row.public() if row else CourseworkCurrent(assignment=None)


def _available_concept_titles(cursor, user_id):
    cursor.execute("""
        SELECT c.title FROM user_vocabulary v JOIN concepts c USING (concept_id)
        WHERE v.user_id=%s ORDER BY c.concept_id
    """, (user_id,))
    vocabulary = cursor.fetchall()
    if not vocabulary:
        vocabulary = coursework_concept_names(cursor)
    return [title for title, in vocabulary]


def _read_focus(cursor, user_id):
    cursor.execute("SELECT concepts FROM learner_focus_concepts WHERE user_id=%s", (user_id,))
    row = cursor.fetchone()
    return json.loads(row[0]) if row is not None else None


def _concept_titles(cursor, user_id):
    focus = _read_focus(cursor, user_id) or []
    return list(dict.fromkeys([*focus, *_available_concept_titles(cursor, user_id)]))


@router.get("/concepts")
def available_concepts(token: SessionToken) -> CourseworkConcepts:
    digest = require_token(token)
    with transaction() as cursor:
        user = current_learner(cursor, digest)
        return CourseworkConcepts(concepts=_concept_titles(cursor, user.id))


@router.get("/focus-concepts")
def focus_concepts(token: SessionToken) -> FocusConcepts:
    digest = require_token(token)
    with transaction() as cursor:
        user = current_learner(cursor, digest)
        concepts = _read_focus(cursor, user.id)
        return FocusConcepts(learner_id=user.id, initialized=concepts is not None, concepts=concepts or [])


@router.put("/focus-concepts", dependencies=mutation, responses=MUTATION_ERRORS | {
    409: {"description": "The learner account changed before saving"},
})
def save_focus_concepts(body: FocusSelection, token: SessionToken) -> FocusConcepts:
    digest = require_token(token)
    with transaction() as cursor:
        user = current_learner(cursor, digest, lock=True)
        if body.learner_id != user.id:
            raise HTTPException(409, "로그인 계정이 바뀌었어요. 화면을 새로 불러와 주세요.")
        existing = _read_focus(cursor, user.id)
        if body.concepts:
            allowed = {*FOCUS_BASE, *(existing or []), *_available_concept_titles(cursor, user.id)}
            if any(title not in allowed for title in body.concepts):
                raise HTTPException(422, "관심 개념 목록에서 선택해 주세요.")
        encoded = json.dumps(body.concepts, ensure_ascii=False)
        if existing is None:
            cursor.execute("INSERT INTO learner_focus_concepts(user_id,concepts) VALUES (%s,%s)",
                           (user.id, encoded))
        else:
            cursor.execute("UPDATE learner_focus_concepts SET concepts=%s WHERE user_id=%s",
                           (encoded, user.id))
    return FocusConcepts(learner_id=user.id, initialized=True, concepts=body.concepts)


def _legacy_history(cursor, user_id):
    cursor.execute("""
        SELECT JSON_UNQUOTE(JSON_EXTRACT(snapshot_json,'$.problem.concept')) FROM coursework_assignments
        WHERE user_id=%s AND snapshot_json IS NOT NULL ORDER BY created_at DESC, id DESC LIMIT 5
    """, (user_id,))
    practiced = [title for title, in cursor.fetchall()]
    cursor.execute("""
        SELECT JSON_EXTRACT(s.grade_json,'$.concepts_to_review') FROM coursework_submissions s
        JOIN coursework_assignments a ON a.id=s.assignment_id
        WHERE a.user_id=%s AND s.grade_json IS NOT NULL
        ORDER BY s.completed_at DESC, a.id DESC, s.code_hash DESC LIMIT 20
    """, (user_id,))
    reviewed = [item["concept"] for recorded, in cursor.fetchall() for item in json.loads(recorded or "[]")]
    return practiced, reviewed


def _generation_context(cursor, user_id, concept, concepts):
    history = coursework_store.generation_history if _live_enabled() else _legacy_history
    practiced, reviewed = history(cursor, user_id)
    wrong = dict.fromkeys(title for title in reviewed if title in concepts)
    return {"concept": concept, "concept_list": concepts, "recent_practiced_concepts": practiced,
            "recent_wrong_concepts": list(wrong)}


def _reserve_generation(digest, lease, concept):
    with transaction() as cursor:
        cursor.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")
        user = current_learner(cursor, digest, lock=True)
        latest = _read(cursor, user.id, published=False)
        unfinished = latest and latest.snapshot is not None and latest.grade is None
        if unfinished and concept in ("auto", latest.snapshot["problem"]["concept"]):
            return latest.public(), None
        concepts = _concept_titles(cursor, user.id)
        if concept != "auto" and concept not in concepts:
            raise HTTPException(422, "Choose a concept from your focus concepts or current vocabulary.")
        if unfinished:
            raise HTTPException(409, "Complete your current assignment before choosing a different concept.")
        if latest and latest.generating:
            raise HTTPException(409, "Assignment generation in progress.")
        if not concepts:
            raise HTTPException(503, "No coursework concepts are available.")
        lease_seconds = (CPYTHON_GENERATION_LEASE_SECONDS if coursework_cpython.enabled()
                         else GENERATION_LEASE_SECONDS)
        if latest and latest.snapshot is None:
            key = latest.id
            cursor.execute("""
                UPDATE coursework_assignments SET generation_token=%s,
                    lease_until=TIMESTAMPADD(SECOND,%s,UTC_TIMESTAMP(6)) WHERE id=%s
            """, (lease, lease_seconds, key))
        else:
            key = str(uuid4())
            cursor.execute("""
                INSERT INTO coursework_assignments(id,user_id,generation_token,lease_until)
                VALUES (%s,%s,%s,TIMESTAMPADD(SECOND,%s,UTC_TIMESTAMP(6)))
            """, (key, user.id, lease, lease_seconds))
        if _live_enabled():
            coursework_store.ensure_owner(cursor, user.id)
        return None, (user.id, key, _generation_context(cursor, user.id, concept, concepts))


def _finish_generation(user_id, key, lease, snapshot):
    with transaction() as cursor:
        cursor.execute("""
            UPDATE coursework_assignments SET snapshot_json=%s, generation_token=NULL, lease_until=NULL
            WHERE id=%s AND user_id=%s AND snapshot_json IS NULL
                AND generation_token=%s AND lease_until > UTC_TIMESTAMP(6)
        """, (json.dumps(snapshot) if snapshot is not None else None, key, user_id, lease))
        if cursor.rowcount != 1:
            raise HTTPException(409, "Generation request expired. Reload the assignment.")
        if snapshot is not None:
            if _live_enabled():
                coursework_store.sync_assignment(cursor, user_id, key)
            return _read(cursor, user_id, key=key).public()


@router.post("/generate", dependencies=mutation, responses=MUTATION_ERRORS | {
    409: {"description": "Generation already in progress or unfinished assignment uses a different concept"},
})
async def generate(token: SessionToken, body: GenerateRequest, response: Response) -> CourseworkCurrent:
    if _rehearsal_archive_enabled():
        await run_in_threadpool(_archived_assignment, require_token(token))
        raise HTTPException(409, "Project generation is closed in this frozen rehearsal.")
    if _live_enabled():
        response.headers["X-Coursework-Source"] = "codegang-v1.2"
    lease = str(uuid4())
    current, work = await run_in_threadpool(_reserve_generation, require_token(token), lease, body.concept)
    if work is None:
        return current
    user_id, key, context = work
    try:
        snapshot = await coursework_ai.generate_coursework(**context)
        snapshot["problem"]["hints"] = assignment_hints(snapshot)
    except coursework_ai.CourseworkError as error:
        _log_failure(error)
        await run_in_threadpool(_finish_generation, user_id, key, lease, None)
        raise HTTPException(503, "Assignment generation unavailable. Please retry.") from None
    return await run_in_threadpool(_finish_generation, user_id, key, lease, snapshot)


def _submission_state(cursor, user_id, assignment, code, code_hash):
    if _live_enabled():
        previous = assignment
        if code != assignment.code:
            row = coursework_store.read(cursor, user_id, key=assignment.id, code_hash=code_hash)
            previous = StoredAssignment(*row)
        if previous.code is not None and previous.code != code:
            raise DatabaseUnavailable("Stored answer differs from the requested submission.")
        return previous.code is not None, previous.grade is not None
    cursor.execute("""
        SELECT grade_json FROM coursework_submissions WHERE assignment_id=%s AND code_hash=%s
    """, (assignment.id, code_hash))
    existing = cursor.fetchone()
    return existing is not None, existing is not None and existing[0] is not None


def _reserve_grade(digest, key, code, code_hash, lease):
    with transaction() as cursor:
        cursor.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")
        user = current_learner(cursor, digest, lock=True)
        assignment = _read(cursor, user.id, key=key)
        if assignment is None:
            raise HTTPException(404, "Assignment not found.")
        if assignment.grading:
            if assignment.code == code:
                return assignment.public(), None
            raise HTTPException(409, "Another submission is being graded.")
        existing, graded = _submission_state(cursor, user.id, assignment, code, code_hash)
        if graded and assignment.code == code:
            return assignment.public(), None
        cursor.execute("UPDATE coursework_assignments SET latest_code_hash=%s WHERE id=%s", (code_hash, key))
        if graded:
            if _live_enabled():
                coursework_store.sync_progress(cursor, user.id, key)
            return _read(cursor, user.id, key=key).public(), None
        lease_seconds = (CPYTHON_GRADING_LEASE_SECONDS if "runner_version" in assignment.snapshot
                         else GRADING_LEASE_SECONDS)
        if existing:
            cursor.execute("""
                UPDATE coursework_submissions SET grading_token=%s, lease_until=TIMESTAMPADD(SECOND,%s,UTC_TIMESTAMP(6))
                WHERE assignment_id=%s AND code_hash=%s
            """, (lease, lease_seconds, key, code_hash))
        else:
            cursor.execute("""
                INSERT INTO coursework_submissions(assignment_id,code_hash,code,grading_token,lease_until)
                VALUES (%s,%s,%s,%s,TIMESTAMPADD(SECOND,%s,UTC_TIMESTAMP(6)))
            """, (key, code_hash, code, lease, lease_seconds))
        if _live_enabled():
            coursework_store.sync_submission(cursor, user.id, key, code_hash)
        return None, (user.id, assignment.snapshot)


def _record_evidence(user_id, key, code_hash, lease, evidence):
    with transaction() as cursor:
        cursor.execute("""
            SELECT 1 FROM coursework_submissions s JOIN coursework_assignments a ON a.id=s.assignment_id
            WHERE a.user_id=%s AND s.assignment_id=%s AND s.code_hash=%s
              AND s.grading_token=%s AND s.lease_until > UTC_TIMESTAMP(6) FOR UPDATE
        """, (user_id, key, code_hash, lease))
        if cursor.fetchone() is None:
            raise HTTPException(409, "Grading request expired. Reload the assignment.")
        coursework_store.save_evidence(cursor, user_id, key, code_hash, evidence)


def _lock_owner(cursor, user_id):
    cursor.execute("""SELECT u.id,u.username,a.project_slug,a.version,u.nickname,u.role,u.created_at
                              FROM users u LEFT JOIN assignments a ON u.id=a.user_id
                              WHERE u.id=%s FOR UPDATE""", (user_id,))
    return Learner(*cursor.fetchone())


def _finish_grade(user_id, key, code_hash, lease, grade):
    with transaction() as cursor:
        if grade is not None:
            learner = _lock_owner(cursor, user_id)
        saved = json.dumps(grade) if grade is not None else None
        cursor.execute("""
            UPDATE coursework_submissions SET grade_json=%s, grading_token=NULL, lease_until=NULL,
                completed_at=IF(%s,UTC_TIMESTAMP(6),NULL)
            WHERE assignment_id=%s AND code_hash=%s AND grading_token=%s AND lease_until > UTC_TIMESTAMP(6)
        """, (saved, grade is not None, key, code_hash, lease))
        if cursor.rowcount != 1:
            raise HTTPException(409, "Grading request expired. Reload the assignment.")
        if _live_enabled():
            coursework_store.sync_submission(cursor, user_id, key, code_hash)
        current = _read(cursor, user_id, key=key).public()
        if grade is not None:
            task = current.assignment
            study.record(cursor, learner, kind="coursework", menu="project", ref="cw:" + key, title=task.title,
                         correct=grade["verdict"] == "정답", concept=task.concept,
                         data={"score": grade["score"], "why": grade["feedback"], "failed_code": task.submission_code,
                               "detail": {"kind": "task", "task_desc": task.title, "message": grade["feedback"]}})
        return current


@router.post("/{id}/submit", dependencies=mutation, responses=MUTATION_ERRORS | BUSY | {
    404: {"description": "Assignment not found"},
})
async def submit(id: UUID, body: CodeSubmission, token: SessionToken, response: Response) -> CourseworkCurrent:
    key, lease = str(id), str(uuid4())
    if _rehearsal_archive_enabled():
        result = await run_in_threadpool(_archived_assignment, require_token(token), key, body.code)
        response.headers["X-Coursework-Source"] = "codegang-v1.2"
        return result
    if _live_enabled():
        response.headers["X-Coursework-Source"] = "codegang-v1.2"
    code_hash = sha256(body.code.encode("utf-8")).digest()
    current, work = await run_in_threadpool(_reserve_grade, require_token(token), key, body.code, code_hash, lease)
    if work is None:
        return current
    user_id, snapshot = work
    try:
        save = partial(_record_evidence, user_id, key, code_hash, lease) if _live_enabled() else None
        grade = await coursework_ai.grade_coursework(snapshot, body.code, save_evidence=save, assignment_id=key)
    except coursework_ai.CourseworkError as error:
        _log_failure(error)
        await run_in_threadpool(_finish_grade, user_id, key, code_hash, lease, None)
        if str(error) == "grade: unsupported_submission":
            raise HTTPException(422, "Unsupported Python syntax. Edit the submission and try again.") from None
        raise HTTPException(503, "Grading unavailable. Your code is saved for retry.") from None
    return await run_in_threadpool(_finish_grade, user_id, key, code_hash, lease, grade)
