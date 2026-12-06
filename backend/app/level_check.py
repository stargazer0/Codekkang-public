"""Versioned entry check for the next intermediate project."""

from pathlib import Path
import json
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from .api.auth import MUTATION_ERRORS, UNAUTHORIZED, SessionToken, current_learner, mutation, require_token
from .database import transaction
from .integrations.coursework_runner import MAX_SOURCE, UnsupportedProgram, run_tests


router = APIRouter(prefix="/api/recommendations", responses={
    **UNAUTHORIZED, 409: {"description": "Placement, version or submission conflict"},
    503: {"description": "Database unavailable"},
})
EXERCISE = json.loads((Path(__file__).parent / "data" / "function-entry-v1.json").read_text(encoding="utf8"))


class CheckResult(BaseModel):
    passed: int
    total: int
    qualified: bool
    version: str


class CheckForm(BaseModel):
    version: str
    title: str
    prompt: str
    starterCode: str
    result: CheckResult | None


class CheckSubmission(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version: Annotated[str, Field(min_length=1, max_length=64)]
    code: Annotated[str, Field(min_length=1, max_length=MAX_SOURCE, repr=False)]
    submissionKey: UUID


def _result(version, passed, total):
    return {"passed": passed, "total": total, "qualified": passed == total, "version": version}


def read_result(cursor, user_id):
    # A prior pass qualifies the learner for subsequent assignments, including after a new form is published.
    cursor.execute("""
        SELECT exercise_version, passed, total FROM level_check_attempts WHERE user_id=%s
        ORDER BY (passed=total) DESC, attempt_id DESC LIMIT 1
    """, (user_id,))
    row = cursor.fetchone()
    return _result(*row) if row else None


def _user(cursor, session, *, lock=False):
    if lock:
        cursor.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")
    user = current_learner(cursor, session, lock=lock)
    if user.slug is None:
        raise HTTPException(409, "Complete placement first.")
    return user


def _previous(cursor, user_id, body):
    cursor.execute("""
        SELECT exercise_version, submitted_code, passed, total FROM level_check_attempts
        WHERE user_id=%s AND submission_key=%s
    """, (user_id, str(body.submissionKey)))
    row = cursor.fetchone()
    if row:
        version, code, passed, total = row
        if (version, code) != (body.version, body.code):
            raise HTTPException(409, "Submission key belongs to another attempt.")
        return _result(version, passed, total)
    if body.version != EXERCISE["version"]:
        raise HTTPException(409, "The exercise has changed. Reload before submitting.")
    result = read_result(cursor, user_id)
    if result and result["qualified"]:
        raise HTTPException(409, "This learner has already qualified.")
    return None


@router.get("/level-check")
def level_check(token: SessionToken) -> CheckForm:
    session = require_token(token)
    with transaction() as cursor:
        user = _user(cursor, session)
        return CheckForm(**{key: EXERCISE[key] for key in ("version", "title", "prompt", "starterCode")},
                         result=read_result(cursor, user.id))


@router.post("/level-check", dependencies=mutation, responses=MUTATION_ERRORS)
def submit_level_check(body: CheckSubmission, token: SessionToken) -> CheckResult:
    session = require_token(token)
    with transaction() as cursor:
        user = _user(cursor, session)
        prior = _previous(cursor, user.id, body)
        if prior:
            return CheckResult(**prior)
    # Grade outside the user lock; confirm the session and submission key once more before recording.
    try:
        run = run_tests(body.code, EXERCISE["tests"])
    except UnsupportedProgram:
        raise HTTPException(422, "Use a supported, bounded Python function.") from None
    with transaction() as cursor:
        user = _user(cursor, session, lock=True)
        prior = _previous(cursor, user.id, body)
        if prior:
            return CheckResult(**prior)
        cursor.execute("""
            INSERT INTO level_check_attempts(user_id, submission_key, exercise_version, submitted_code, passed, total)
            VALUES (%s,%s,%s,%s,%s,%s)
        """, (user.id, str(body.submissionKey), body.version, body.code, run["passed"], run["total"]))
        return CheckResult(**_result(body.version, run["passed"], run["total"]))
