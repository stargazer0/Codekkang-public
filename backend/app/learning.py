import json
from dataclasses import replace
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field, StrictInt

from .api.auth import MUTATION_ERRORS, UNAUTHORIZED, Learner, SessionToken, current_learner, mutation, require_token
from .attribution import Attribution
from .database import transaction
from .history import Concept, step_concept
from . import study
from .integrations import coursework_runner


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
    vocabulary: Concept | None = None


class Quiz(BaseModel):
    id: str
    kind: Literal["choice", "blank", "order"] = "choice"
    prompt: str
    choices: list[str] = Field(default_factory=list)


class FunctionQuiz(BaseModel):
    id: str
    kind: Literal["function"] = "function"
    prompt: str
    starterCode: str


class Explanation(BaseModel):
    id: str
    prompt: str
    rubricVersion: int
    maxScore: int


class Project(BaseModel):
    slug: str
    version: int
    title: str
    overview: str | None = Field(default=None, exclude_if=lambda value: value is None)
    isSample: bool
    attribution: Attribution | None = Field(default=None, exclude_if=lambda value: value is None)
    stepNumber: int
    step: Step
    quiz: Quiz | FunctionQuiz
    progress: Progress
    explanation: Explanation | None = None


class LeveledProject(Project):
    nextLevel: Literal["BEGINNER", "INTERMEDIATE"]


class QuizSubmission(BaseModel):
    model_config = ConfigDict(extra="forbid")
    projectSlug: str = Field(min_length=1, max_length=64)
    version: StrictInt = Field(ge=1, le=4294967295)
    questionId: str = Field(min_length=1, max_length=64)
    submissionKey: UUID


class ChoiceSubmission(QuizSubmission):
    choiceIndex: StrictInt = Field(ge=0, le=4294967295)


class AnswerSubmission(QuizSubmission):
    answer: Annotated[str, Field(min_length=1, max_length=coursework_runner.MAX_SOURCE)] | Annotated[
        list[Annotated[StrictInt, Field(ge=0, le=99)]], Field(min_length=2, max_length=100)
    ]


class QuizResult(BaseModel):
    correct: bool
    progress: Progress
    user: dict | None = None
    rewards: dict | None = None
    new_badges: list | None = None
    attendance: dict | None = None
    streak_update: dict | None = None
    vocab_added: list | None = None


def _progress(score: int) -> Progress:
    return Progress(score=score, completed=int(score == 100))


def _course_document(cursor, user):
    cursor.execute(
        "SELECT document FROM course_projects WHERE slug = %s AND version = %s",
        (user.slug, user.version),
    )
    row = cursor.fetchone()
    return json.loads(row[0]) if row else None


def _completed_steps(cursor, user) -> set[str]:
    cursor.execute(
        """
        SELECT step_id FROM step_progress
        WHERE user_id = %s AND project_slug = %s AND version = %s AND score = 100
        """,
        (user.id, user.slug, user.version),
    )
    return {step_id for (step_id,) in cursor.fetchall()}


def _current_step(steps, completed):
    # Completed projects reopen on the final step with their saved result.
    return next((i for i, step in enumerate(steps) if step["id"] not in completed), len(steps) - 1)


def _course_progress(steps, completed) -> Progress:
    count = sum(step["id"] in completed for step in steps)
    return Progress(score=100 * count // len(steps), completed=count, total=len(steps))


class PastProject(BaseModel):
    slug: str
    version: int
    title: str


@router.get("/my-projects/previous", responses=UNAUTHORIZED)
def previous_projects(token: SessionToken) -> list[PastProject]:
    digest = require_token(token)
    with transaction() as cursor:
        user = current_learner(cursor, digest)
        cursor.execute(
            """
            SELECT p.slug, p.version, p.title FROM learner_projects AS e
            JOIN project_versions AS p ON p.slug = e.project_slug AND p.version = e.version
            WHERE e.user_id = %s AND (e.project_slug, e.version) <> (%s, %s)
            ORDER BY p.title, p.version DESC
            """,
            (user.id, user.slug, user.version),
        )
        return [PastProject(slug=s, version=v, title=t) for s, v, t in cursor.fetchall()]


def _enrolled_project(cursor, user: Learner, slug: str, version: int | None) -> Learner:
    if slug == user.slug and version in (None, user.version):
        return user
    if version is not None:
        cursor.execute(
            "SELECT 1 FROM learner_projects WHERE user_id = %s AND project_slug = %s AND version = %s",
            (user.id, slug, version),
        )
        if cursor.fetchone():
            return replace(user, slug=slug, version=version)
    raise HTTPException(404, "Project not found.")


@router.get("/projects/{slug}", responses=UNAUTHORIZED | {404: {"description": "Project not found"}})
def project(slug: str, token: SessionToken, version: int | None = None, stepId: str | None = None) -> LeveledProject | Project:
    digest = require_token(token)
    with transaction() as cursor:
        user = _enrolled_project(cursor, current_learner(cursor, digest), slug, version)
        document = _course_document(cursor, user)
        if document is not None:
            steps = document["steps"]
            completed = _completed_steps(cursor, user)
            index = _current_step(steps, completed)
            if stepId is not None:
                index = next((i for i, item in enumerate(steps[:index + 1]) if item["id"] == stepId), -1)
                if index < 0:
                    raise HTTPException(404, "Step not available.")
            step = steps[index]
            quiz = step["quiz"]
            task = step.get("explanation")
            response = dict(
                slug=user.slug, version=user.version, title=document["title"], isSample=document["isSample"],
                attribution=document.get("attribution"), overview=document.get("overview"),
                stepNumber=index + 1, step=Step(**step, vocabulary=step_concept(cursor, slug, user.version, step["id"])),
                quiz=_public_quiz(quiz),
                progress=_course_progress(steps, completed),
                explanation=Explanation(id=task["id"], prompt=task["prompt"], rubricVersion=task["rubric"]["version"],
                                        maxScore=sum(c["maxPoints"] for c in task["rubric"]["criteria"])) if task else None,
            )
            if "nextLevel" in document:
                return LeveledProject(**response, nextLevel=document["nextLevel"])
            return Project(**response)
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
        if row is None or stepId is not None and stepId != row[1]:
            raise HTTPException(404, "Step not available.")
        word = step_concept(cursor, slug, user.version, row[1])
    title, step_id, step_title, code, concept, hint, q_id, prompt, choices, score = row
    return Project(
        slug=slug, version=user.version, title=title, isSample=True, stepNumber=1,
        step=Step(id=step_id, title=step_title, code=code, concept=concept, hint=hint, vocabulary=word),
        quiz=Quiz(id=q_id, prompt=prompt, choices=json.loads(choices)),
        progress=_progress(score),
    )


def _legacy_attempt(cursor, user, body: ChoiceSubmission, receipt=False) -> QuizResult:
    key = str(body.submissionKey)
    intent = (body.projectSlug, body.version, body.questionId, body.choiceIndex)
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
    _save_step(cursor, user, step_id, score)
    return _record_answer(cursor, user, body, correct, _progress(score), body.questionId, receipt, step_id)


def _record_answer(cursor, user, body, correct, progress, title, receipt, step_id):
    ref = f"project:{user.slug}:{user.version}:{body.questionId}"
    data = {}
    if correct and progress.completed == progress.total:
        data["completed_project"] = f"{user.slug}:{user.version}"
    word = step_concept(cursor, user.slug, user.version, step_id)
    reward = study.record(cursor, user, kind="project", menu="project", ref=ref, title=title,
                          correct=correct, concept=word.term if word else "", data=data)
    if receipt and reward.get("user"):
        # A previous version can be practiced without changing the current pin.
        cursor.execute("SELECT project_slug FROM assignments WHERE user_id=%s", (user.id,))
        reward["user"]["project_slug"] = cursor.fetchone()[0]
    return QuizResult(correct=correct, progress=progress, **(reward if receipt else {}))


def _save_step(cursor, user, step_id, score) -> None:
    cursor.execute(
        """
        INSERT INTO step_progress(user_id, project_slug, version, step_id, score)
        VALUES (%s, %s, %s, %s, %s)
        ON DUPLICATE KEY UPDATE score = GREATEST(score, VALUES(score))
        """,
        (user.id, user.slug, user.version, step_id, score),
    )


def _public_quiz(quiz):
    if quiz["kind"] == "function":
        return FunctionQuiz(id=quiz["id"], prompt=quiz["prompt"], starterCode=quiz["signature"] + "\n    pass")
    return Quiz(id=quiz["id"], kind=quiz["kind"], prompt=quiz["prompt"], choices=quiz.get("choices", []))


def _grade(quiz, answer: int | str | list[int]) -> bool:
    if quiz["kind"] == "function":
        if not isinstance(answer, str) or not answer.strip():
            raise HTTPException(422, "Submit a Python function.")
        try:
            result = coursework_runner.run_tests(answer, quiz["tests"])
        except coursework_runner.UnsupportedProgram:
            raise HTTPException(422, "Use the supported Python function syntax.") from None
        return result["passed"] == result["total"]
    if quiz["kind"] == "blank":
        # Blank answers are case-sensitive. Only surrounding whitespace is ignored.
        if not isinstance(answer, str) or not answer.strip() or len(answer) > 255:
            raise HTTPException(422, "Enter a blank answer of 1 to 255 characters.")
        return answer.strip() == quiz["answer"].strip()
    count = len(quiz["choices"])
    if quiz["kind"] == "order":
        if not isinstance(answer, list) or sorted(answer) != list(range(count)):
            raise HTTPException(422, "Place every item exactly once.")
    elif not isinstance(answer, int) or not 0 <= answer < count:
        raise HTTPException(422, "Select one of the choices.")
    return answer == quiz["answer"]


def _course_attempt(cursor, user, document, body: ChoiceSubmission | AnswerSubmission, receipt=False) -> QuizResult:
    key = str(body.submissionKey)
    answer = body.choiceIndex if isinstance(body, ChoiceSubmission) else body.answer
    cursor.execute(
        """
        SELECT project_slug, version, question_id, answer_json, is_correct,
               score_after, completed_after, total_after
        FROM project_responses WHERE user_id = %s AND submission_key = %s
        """,
        (user.id, key),
    )
    prior = cursor.fetchone()
    if prior:
        if prior[:3] != (user.slug, user.version, body.questionId) or json.loads(prior[3]) != answer:
            raise HTTPException(409, "Submission key belongs to a different attempt.")
        return QuizResult(
            correct=bool(prior[4]), progress=Progress(score=prior[5], completed=prior[6], total=prior[7])
        )

    steps = document["steps"]
    step = next((step for step in steps if step["quiz"]["id"] == body.questionId), None)
    if step is None:
        raise HTTPException(404, "Quiz not found.")
    completed = _completed_steps(cursor, user)
    if step["id"] not in completed and steps[_current_step(steps, completed)]["id"] != step["id"]:
        raise HTTPException(409, "Complete the current step first.")
    correct = _grade(step["quiz"], answer)
    if correct and step["id"] not in completed:
        _save_step(cursor, user, step["id"], 100)
        completed.add(step["id"])
    progress = _course_progress(steps, completed)
    cursor.execute(
        """
        INSERT INTO project_responses(
            user_id, submission_key, project_slug, version, question_id, answer_json,
            is_correct, score_after, completed_after, total_after
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """,
        (user.id, key, user.slug, user.version, body.questionId, json.dumps(answer),
         correct, progress.score, progress.completed, progress.total),
    )
    return _record_answer(cursor, user, body, correct, progress, step["title"], receipt, step["id"])


@router.post(
    "/quiz-attempts", response_model_exclude_none=True,
    dependencies=mutation,
    responses=UNAUTHORIZED | MUTATION_ERRORS | {
        404: {"description": "Quiz not found"},
        409: {"description": "Submission key reused or earlier step incomplete"},
    },
)
def submit_quiz(body: ChoiceSubmission | AnswerSubmission, token: SessionToken, receipt: bool = False) -> QuizResult:
    digest = require_token(token)
    with transaction() as cursor:
        user = current_learner(cursor, digest, lock=True)
        user = _enrolled_project(cursor, user, body.projectSlug, body.version)
        document = _course_document(cursor, user)
        if document is not None:
            return _course_attempt(cursor, user, document, body, receipt)
        if not isinstance(body, ChoiceSubmission):
            raise HTTPException(422, "Select one of the choices.")
        return _legacy_attempt(cursor, user, body, receipt)
