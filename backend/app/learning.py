import json
from uuid import UUID

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field, StrictInt

from .api.auth import MUTATION_ERRORS, UNAUTHORIZED, SessionToken, current_learner, mutation, require_token
from .database import transaction


router = APIRouter(prefix="/api", responses={503: {"description": "Database unavailable"}})


class Progress(BaseModel):
    score: int
    completed: int
    total: int = 1


class Step(BaseModel):
    id: str
    title: str
    code: str
    concept: str
    hint: str


class Quiz(BaseModel):
    id: str
    prompt: str
    choices: list[str]


class Project(BaseModel):
    slug: str
    version: int
    title: str
    step: Step
    quiz: Quiz
    progress: Progress


class QuizSubmission(BaseModel):
    model_config = ConfigDict(extra="forbid")
    projectSlug: str = Field(min_length=1, max_length=64)
    version: StrictInt = Field(ge=1, le=4294967295)
    questionId: str = Field(min_length=1, max_length=64)
    choiceIndex: StrictInt = Field(ge=0)
    submissionKey: UUID


class QuizResult(BaseModel):
    correct: bool
    progress: Progress


def _progress(score: int) -> Progress:
    return Progress(score=score, completed=int(score == 100))


@router.get("/projects/{slug}", responses=UNAUTHORIZED | {404: {"description": "Project not found"}})
def project(slug: str, token: SessionToken) -> Project:
    digest = require_token(token)
    with transaction() as cursor:
        user = current_learner(cursor, digest)
        if slug != user.slug:
            raise HTTPException(404, "Project not found.")
        cursor.execute(
            """
            SELECT p.title, s.step_id, s.title, s.code, s.concept, s.hint,
                   q.question_id, q.prompt, q.choices_json, COALESCE(sp.score, 0)
            FROM project_versions AS p
            JOIN steps AS s ON s.project_slug = p.slug AND s.version = p.version
            JOIN questions AS q ON q.project_slug = s.project_slug
                AND q.version = s.version AND q.step_id = s.step_id
            LEFT JOIN step_progress AS sp ON sp.user_id = %s AND sp.project_slug = s.project_slug
                AND sp.version = s.version AND sp.step_id = s.step_id
            WHERE p.slug = %s AND p.version = %s
            ORDER BY s.step_id, q.question_id LIMIT 1
            """,
            (user.id, slug, user.version),
        )
        row = cursor.fetchone()
    if row is None:
        raise HTTPException(404, "Project not found.")
    title, step_id, step_title, code, concept, hint, q_id, prompt, choices, score = row
    return Project(
        slug=slug, version=user.version, title=title,
        step=Step(id=step_id, title=step_title, code=code, concept=concept, hint=hint),
        quiz=Quiz(id=q_id, prompt=prompt, choices=json.loads(choices)),
        progress=_progress(score),
    )


@router.post(
    "/quiz-attempts",
    dependencies=mutation,
    responses=UNAUTHORIZED | MUTATION_ERRORS | {
        404: {"description": "Quiz not found"},
        409: {"description": "Submission key reused with different intent"},
    },
)
def submit_quiz(body: QuizSubmission, token: SessionToken) -> QuizResult:
    digest = require_token(token)
    key = str(body.submissionKey)
    intent = (body.projectSlug, body.version, body.questionId, body.choiceIndex)
    with transaction() as cursor:
        user = current_learner(cursor, digest, lock=True)
        cursor.execute(
            """
            SELECT project_slug, version, question_id, choice_index, is_correct, score_after
            FROM quiz_attempts WHERE user_id = %s AND submission_key = %s
            """,
            (user.id, key),
        )
        prior = cursor.fetchone()
        if prior and prior[:4] != intent:
            raise HTTPException(409, "Submission key belongs to a different attempt.")
        if (body.projectSlug, body.version) != (user.slug, user.version):
            raise HTTPException(404, "Quiz not found.")
        if prior:
            return QuizResult(correct=bool(prior[4]), progress=_progress(prior[5]))

        cursor.execute(
            """
            SELECT q.step_id, JSON_LENGTH(q.choices_json), q.correct_index, COALESCE(sp.score, 0)
            FROM questions AS q
            LEFT JOIN step_progress AS sp ON sp.user_id = %s AND sp.project_slug = q.project_slug
                AND sp.version = q.version AND sp.step_id = q.step_id
            WHERE q.project_slug = %s AND q.version = %s AND q.question_id = %s
            """,
            (user.id, user.slug, user.version, body.questionId),
        )
        question = cursor.fetchone()
        if question is None:
            raise HTTPException(404, "Quiz not found.")
        step_id, choice_count, correct_index, previous_score = question
        if body.choiceIndex >= choice_count:
            raise HTTPException(422, "Choice index is out of range.")
        correct = body.choiceIndex == correct_index
        score = 100 if correct else previous_score
        cursor.execute(
            """
            INSERT INTO quiz_attempts(
                user_id, submission_key, project_slug, version,
                question_id, choice_index, is_correct, score_after
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (user.id, key, *intent, correct, score),
        )
        cursor.execute(
            """
            INSERT INTO step_progress(user_id, project_slug, version, step_id, score)
            VALUES (%s, %s, %s, %s, %s)
            ON DUPLICATE KEY UPDATE score = GREATEST(score, VALUES(score))
            """,
            (user.id, user.slug, user.version, step_id, score),
        )
        return QuizResult(correct=correct, progress=_progress(score))
