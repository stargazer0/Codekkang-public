"""Authenticated, persisted function exercises from the department coursework service."""

from dataclasses import dataclass
from hashlib import sha256
import json
import logging
import re
from typing import Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field, field_validator
from starlette.concurrency import run_in_threadpool

from ..concept_catalog import coursework_concept_names
from ..database import transaction
from ..integrations import coursework_ai
from .auth import MUTATION_ERRORS, UNAUTHORIZED, SessionToken, current_learner, mutation, require_token


router = APIRouter(prefix="/api/coursework", responses=UNAUTHORIZED | {
    503: {"description": "Database or coursework service unavailable"},
})
BUSY = {409: {"description": "Another request is in progress"}}
# Up to two generation calls, a rubric call and bounded local validation.
GENERATION_LEASE_SECONDS = 390
# Two department requests of up to 120s, plus time to run tests and commit the grade.
GRADING_LEASE_SECONDS = 270
log = logging.getLogger("uvicorn.error")


def _log_failure(error):
    stage, _, reason = str(error).partition(": ")
    if stage not in {"coursework", "generate", "rubric", "grade"}:
        stage = "coursework"
    safe_reasons = coursework_ai.UPSTREAM_ERRORS | {
        "invalid_request", "invalid_response", "network_error", "unconfigured",
        "unusable_tests", "unsupported_submission", "fake_provider", "concept_mismatch", "unknown_concept",
    }
    if reason not in safe_reasons and not re.fullmatch(r"http_[345][0-9]{2}", reason):
        reason = "unknown_error"
    log.warning("Coursework failure stage=%s reason=%s", stage, reason)


class GenerateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    concept: str = Field(min_length=1, max_length=255)


class CourseworkConcepts(BaseModel):
    concepts: list[str]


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


class CourseworkGrade(BaseModel):
    score: int = Field(ge=0, le=100)
    verdict: Literal["정답", "오류", "의도와 다름"]
    feedback: str


class CourseworkAssignment(BaseModel):
    id: UUID
    concept: str
    title: str
    story: str
    intent: str
    signature: str
    starter_code: str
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
            status=status, submission_code=self.code,
            grade=CourseworkGrade.model_validate(self.grade) if self.grade is not None else None,
        ))


def _read(cursor, user_id, *, key=None, published=True):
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


@router.get("/current")
def current(token: SessionToken) -> CourseworkCurrent:
    digest = require_token(token)
    with transaction() as cursor:
        user = current_learner(cursor, digest)
        row = _read(cursor, user.id)
        return row.public() if row else CourseworkCurrent(assignment=None)


def _concept_titles(cursor, user_id):
    cursor.execute("""
        SELECT c.title FROM user_vocabulary v JOIN concepts c USING (concept_id)
        WHERE v.user_id=%s ORDER BY c.concept_id
    """, (user_id,))
    vocabulary = cursor.fetchall()
    if not vocabulary:
        vocabulary = coursework_concept_names(cursor)
    return [title for title, in vocabulary]


@router.get("/concepts")
def available_concepts(token: SessionToken) -> CourseworkConcepts:
    digest = require_token(token)
    with transaction() as cursor:
        user = current_learner(cursor, digest)
        return CourseworkConcepts(concepts=_concept_titles(cursor, user.id))


def _generation_context(cursor, user_id, concept, concepts):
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
    wrong = {}
    for recorded, in cursor.fetchall():
        for item in json.loads(recorded or "[]"):
            if item["concept"] in concepts:
                wrong[item["concept"]] = None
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
            raise HTTPException(422, "Choose a concept from your current vocabulary.")
        if unfinished:
            raise HTTPException(409, "Complete your current assignment before choosing a different concept.")
        if latest and latest.generating:
            raise HTTPException(409, "Assignment generation in progress.")
        if not concepts:
            raise HTTPException(503, "No coursework concepts are available.")
        if latest and latest.snapshot is None:
            key = latest.id
            cursor.execute("""
                UPDATE coursework_assignments SET generation_token=%s,
                    lease_until=TIMESTAMPADD(SECOND,%s,UTC_TIMESTAMP(6)) WHERE id=%s
            """, (lease, GENERATION_LEASE_SECONDS, key))
        else:
            key = str(uuid4())
            cursor.execute("""
                INSERT INTO coursework_assignments(id,user_id,generation_token,lease_until)
                VALUES (%s,%s,%s,TIMESTAMPADD(SECOND,%s,UTC_TIMESTAMP(6)))
            """, (key, user.id, lease, GENERATION_LEASE_SECONDS))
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
            return _read(cursor, user_id, key=key).public()


@router.post("/generate", dependencies=mutation, responses=MUTATION_ERRORS | {
    409: {"description": "Generation already in progress or unfinished assignment uses a different concept"},
})
async def generate(token: SessionToken, body: GenerateRequest) -> CourseworkCurrent:
    lease = str(uuid4())
    current, work = await run_in_threadpool(_reserve_generation, require_token(token), lease, body.concept)
    if work is None:
        return current
    user_id, key, context = work
    try:
        snapshot = await coursework_ai.generate_coursework(**context)
    except coursework_ai.CourseworkError as error:
        _log_failure(error)
        await run_in_threadpool(_finish_generation, user_id, key, lease, None)
        raise HTTPException(503, "Assignment generation unavailable. Please retry.") from None
    return await run_in_threadpool(_finish_generation, user_id, key, lease, snapshot)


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
        cursor.execute("""
            SELECT grade_json FROM coursework_submissions WHERE assignment_id=%s AND code_hash=%s
        """, (key, code_hash))
        existing = cursor.fetchone()
        cursor.execute("UPDATE coursework_assignments SET latest_code_hash=%s WHERE id=%s", (code_hash, key))
        if existing and existing[0] is not None:
            return _read(cursor, user.id, key=key).public(), None
        if existing:
            cursor.execute("""
                UPDATE coursework_submissions SET grading_token=%s, lease_until=TIMESTAMPADD(SECOND,%s,UTC_TIMESTAMP(6))
                WHERE assignment_id=%s AND code_hash=%s
            """, (lease, GRADING_LEASE_SECONDS, key, code_hash))
        else:
            cursor.execute("""
                INSERT INTO coursework_submissions(assignment_id,code_hash,code,grading_token,lease_until)
                VALUES (%s,%s,%s,%s,TIMESTAMPADD(SECOND,%s,UTC_TIMESTAMP(6)))
            """, (key, code_hash, code, lease, GRADING_LEASE_SECONDS))
        return None, (user.id, assignment.snapshot)


def _finish_grade(user_id, key, code_hash, lease, grade):
    with transaction() as cursor:
        saved = json.dumps(grade) if grade is not None else None
        cursor.execute("""
            UPDATE coursework_submissions SET grade_json=%s, grading_token=NULL, lease_until=NULL,
                completed_at=IF(%s,UTC_TIMESTAMP(6),NULL)
            WHERE assignment_id=%s AND code_hash=%s AND grading_token=%s AND lease_until > UTC_TIMESTAMP(6)
        """, (saved, grade is not None, key, code_hash, lease))
        if cursor.rowcount != 1:
            raise HTTPException(409, "Grading request expired. Reload the assignment.")
        return _read(cursor, user_id, key=key).public()


@router.post("/{id}/submit", dependencies=mutation, responses=MUTATION_ERRORS | BUSY | {
    404: {"description": "Assignment not found"},
})
async def submit(id: UUID, body: CodeSubmission, token: SessionToken) -> CourseworkCurrent:
    key, lease = str(id), str(uuid4())
    code_hash = sha256(body.code.encode("utf-8")).digest()
    current, work = await run_in_threadpool(_reserve_grade, require_token(token), key, body.code, code_hash, lease)
    if work is None:
        return current
    user_id, snapshot = work
    try:
        grade = await coursework_ai.grade_coursework(snapshot, body.code)
    except coursework_ai.CourseworkError as error:
        _log_failure(error)
        await run_in_threadpool(_finish_grade, user_id, key, code_hash, lease, None)
        if str(error) == "grade: unsupported_submission":
            raise HTTPException(422, "Unsupported Python syntax. Edit the submission and try again.") from None
        raise HTTPException(503, "Grading unavailable. Your code is saved for retry.") from None
    return await run_in_threadpool(_finish_grade, user_id, key, code_hash, lease, grade)
