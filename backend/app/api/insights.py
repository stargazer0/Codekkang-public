from dataclasses import dataclass
from datetime import datetime
import json
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Path
from pydantic import BaseModel, ConfigDict, Field
from pymysql.err import IntegrityError

from ..attribution import Attribution
from ..concept_catalog import (
    DictionaryEntry, Section, concept_section, dictionary_entries, saved_design_categories, vocabulary_term,
)
from ..database import transaction
from ..history import Attempt, Concept, load_recent_misses
from .auth import MUTATION_ERRORS, UNAUTHORIZED, SessionToken, current_learner, mutation, require_token


router = APIRouter(prefix="/api", responses={
    **UNAUTHORIZED, 503: {"description": "Database unavailable"},
})
REVIEW_LIMIT = 20


class ConceptDictionary(BaseModel):
    items: list[DictionaryEntry]


@router.get("/concept-dictionary")
def concept_dictionary(token: SessionToken) -> ConceptDictionary:
    digest = require_token(token)
    with transaction() as cursor:
        current_learner(cursor, digest)
        return ConceptDictionary(items=dictionary_entries(cursor))


VocabularyStatus = Literal["REVIEW", "MEMORIZED"]
ConceptId = Annotated[str, Path(min_length=1, max_length=64, pattern=r"^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$")]


class SavedCard(Concept):
    section: Section
    status: VocabularyStatus


class Vocabulary(BaseModel):
    items: list[SavedCard]


class SaveVocabulary(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SetVocabularyStatus(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: VocabularyStatus


class VocabularyStatusResult(BaseModel):
    id: str
    status: VocabularyStatus


@router.get("/vocabulary")
def vocabulary(token: SessionToken) -> Vocabulary:
    digest = require_token(token)
    with transaction() as cursor:
        user = current_learner(cursor, digest)
        cursor.execute(
            """
            SELECT c.concept_id, c.title, c.description, v.status
            FROM user_vocabulary AS v JOIN concepts AS c ON c.concept_id = v.concept_id
            WHERE v.user_id = %s ORDER BY c.title, c.concept_id
            """,
            (user.id,),
        )
        rows = cursor.fetchall()
        categories = saved_design_categories(cursor, (title for _, title, _, _ in rows))
        return Vocabulary(items=[
            SavedCard(id=concept_id, term=title, definition=description, status=status,
                      section=concept_section(concept_id, title, categories.get(title)))
            for concept_id, title, description, status in rows
        ])


@router.put("/vocabulary/{conceptId}", dependencies=mutation,
            responses=MUTATION_ERRORS | {404: {"description": "Concept not found"}})
def save_vocabulary(
    conceptId: ConceptId,
    body: SaveVocabulary,
    token: SessionToken,
) -> Concept:
    digest = require_token(token)
    with transaction() as cursor:
        user = current_learner(cursor, digest)
        row = vocabulary_term(cursor, conceptId)
        if row is None:
            raise HTTPException(404, "Concept not found.")
        try:
            cursor.execute(
                "INSERT INTO user_vocabulary(user_id, concept_id) VALUES (%s, %s)",
                (user.id, row[0]),
            )
        except IntegrityError as error:
            # The composite primary key makes simultaneous saves and retries idempotent.
            if error.args[0] != 1062:
                raise
        return Concept(id=row[0], term=row[1], definition=row[2])


@router.patch("/vocabulary/{conceptId}", dependencies=mutation,
              responses=MUTATION_ERRORS | {404: {"description": "Saved card not found"}})
def set_vocabulary_status(
    conceptId: ConceptId, body: SetVocabularyStatus, token: SessionToken,
) -> VocabularyStatusResult:
    digest = require_token(token)
    with transaction() as cursor:
        user = current_learner(cursor, digest)
        cursor.execute("SELECT status FROM user_vocabulary WHERE user_id = %s AND concept_id = %s FOR UPDATE",
                       (user.id, conceptId))
        row = cursor.fetchone()
        if row is None:
            raise HTTPException(404, "Saved card not found.")
        if row[0] != body.status:
            cursor.execute("UPDATE user_vocabulary SET status = %s WHERE user_id = %s AND concept_id = %s",
                           (body.status, user.id, conceptId))
        return VocabularyStatusResult(id=conceptId, status=body.status)


class ReviewItem(BaseModel):
    projectSlug: str
    version: int
    projectTitle: str
    stepId: str
    stepTitle: str
    questionId: str
    prompt: str
    hint: str
    submittedAnswer: str
    attemptedAt: datetime | None
    recovered: bool
    attribution: Attribution | None = Field(default=None, exclude_if=lambda value: value is None)


class ReviewGroup(BaseModel):
    concept: Concept
    wrongCount: int
    items: list[ReviewItem]


class Review(BaseModel):
    groups: list[ReviewGroup]


@dataclass(frozen=True)
class QuestionDetail:
    project_title: str
    step_title: str
    hint: str
    prompt: str
    choices: list[str]
    attribution: Attribution | None = None

    def display_answer(self, answer: int | str | list[int]) -> str:
        if isinstance(answer, int):
            return self.choices[answer]
        if isinstance(answer, list):
            return "\n".join(self.choices[index] for index in answer)
        return answer


def _questions(cursor, slug: str, version: int) -> dict[str, QuestionDetail]:
    cursor.execute(
        "SELECT document FROM course_projects WHERE slug = %s AND version = %s",
        (slug, version),
    )
    row = cursor.fetchone()
    if row:
        doc = json.loads(row[0])
        credit = Attribution.model_validate(doc["attribution"]) if "attribution" in doc else None
        return {
            step["quiz"]["id"]: QuestionDetail(
                doc["title"], step["title"], step["hint"], step["quiz"]["prompt"],
                step["quiz"].get("choices", []), credit,
            )
            for step in doc["steps"]
        }
    cursor.execute(
        """
        SELECT q.question_id, p.title, s.title, s.hint, q.prompt, q.choices_json
        FROM questions AS q
        JOIN project_versions AS p ON p.slug = q.project_slug AND p.version = q.version
        JOIN steps AS s ON s.project_slug = q.project_slug AND s.version = q.version AND s.step_id = q.step_id
        WHERE q.project_slug = %s AND q.version = %s
        """,
        (slug, version),
    )
    return {
        qid: QuestionDetail(project, step, hint, prompt, json.loads(choices))
        for qid, project, step, hint, prompt, choices in cursor.fetchall()
    }


def _review(cursor, wrongs: list[Attempt]) -> Review:
    questions = {}
    groups = {}
    for miss in wrongs:
        project = (miss.project_slug, miss.version)
        if project not in questions:
            questions[project] = _questions(cursor, *project)
        question = questions[project][miss.question_id]
        if miss.concept.id not in groups:
            groups[miss.concept.id] = ReviewGroup(concept=miss.concept, wrongCount=0, items=[])
        group = groups[miss.concept.id]
        group.items.append(ReviewItem(
            projectSlug=miss.project_slug, version=miss.version, projectTitle=question.project_title,
            stepId=miss.step_id, stepTitle=question.step_title, questionId=miss.question_id,
            prompt=question.prompt, hint=question.hint, submittedAnswer=question.display_answer(miss.answer),
            attemptedAt=miss.attempted_at, recovered=miss.recovered, attribution=question.attribution,
        ))
        group.wrongCount += 1
    return Review(groups=list(groups.values()))


@router.get("/review")
def review(token: SessionToken) -> Review:
    """Group the learner's 20 latest incorrect submissions, including their subsequent recovery."""
    digest = require_token(token)
    with transaction() as cursor:
        user = current_learner(cursor, digest)
        return _review(cursor, load_recent_misses(cursor, user.id, REVIEW_LIMIT))
