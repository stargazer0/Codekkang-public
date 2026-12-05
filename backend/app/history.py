"""Read a learner's quiz history against the catalog version used for each submission."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime, timezone
import json

from pydantic import BaseModel


class Concept(BaseModel):
    id: str
    term: str
    definition: str


def step_concept(cursor, slug: str, version: int, step_id: str) -> Concept | None:
    cursor.execute(
        """
        SELECT c.concept_id, c.title, c.description
        FROM step_concepts AS s JOIN concepts AS c ON c.concept_id = s.concept_id
        WHERE s.project_slug = %s AND s.version = %s AND s.step_id = %s
        """,
        (slug, version, step_id),
    )
    row = cursor.fetchone()
    return Concept(id=row[0], term=row[1], definition=row[2]) if row else None


@dataclass(frozen=True)
class Attempt:
    project_slug: str
    version: int
    question_id: str
    step_id: str
    concept: Concept
    submission_key: str
    correct: bool
    attempted_at: datetime | None
    answer: int | str | list[int] | None
    recovered: bool


# The shared history contains only grading metadata. Raw answers are fetched
# solely for the bounded set of wrong submissions displayed to their author.
_HISTORY = """
    WITH history AS (
        SELECT project_slug, version, question_id, submission_key, is_correct,
               attempted_at, (score_after = 100) AS completed_after, 2 AS source_id
        FROM quiz_attempts WHERE user_id = %s
        UNION ALL
        SELECT project_slug, version, question_id, submission_key, is_correct,
               attempted_at, completed_after, 3 AS source_id
        FROM project_responses WHERE user_id = %s
    )
"""
_COLUMNS = """
    SELECT a.project_slug, a.version, a.question_id, s.step_id,
           c.concept_id, c.title, c.description, a.submission_key, a.is_correct, a.attempted_at
"""
_CONCEPT_JOINS = """
    JOIN step_concepts AS s ON s.project_slug = a.project_slug
        AND s.version = a.version AND s.question_id = a.question_id
    JOIN concepts AS c ON c.concept_id = s.concept_id
"""
_NEWEST_FIRST = " ORDER BY a.attempted_at DESC, a.submission_key DESC"


def _attempts(cursor) -> list[Attempt]:
    return [
        Attempt(
            project_slug=slug, version=version, question_id=question, step_id=step,
            concept=Concept(id=concept, term=title, definition=description),
            submission_key=key, correct=bool(correct),
            attempted_at=when.replace(tzinfo=timezone.utc) if when is not None else None,
            answer=json.loads(answer) if answer is not None else None, recovered=bool(recovered),
        )
        for slug, version, question, step, concept, title, description, key,
        correct, when, answer, recovered in cursor.fetchall()
    ]


def load_recent_first_attempts(
    cursor, user_id: int, project_pins: Iterable[tuple[str, int]], since: datetime, now: datetime, limit: int,
) -> list[Attempt]:
    """Select distinct first-ever questions in the given pins and UTC interval."""
    pins = sorted(project_pins)
    if not pins:
        return []
    placeholders = ", ".join(["(%s, %s)"] * len(pins))
    # Rank before filtering by date. An undated pre-migration attempt always
    # predates recorded timestamps and makes a later retry ineligible.
    sql = f"""
        {_HISTORY}, ranked AS (
            SELECT h.*, ROW_NUMBER() OVER (
                PARTITION BY project_slug, version, question_id
                ORDER BY attempted_at ASC, submission_key ASC
            ) AS first_rank
            FROM history AS h WHERE (project_slug, version) IN ({placeholders})
        )
        {_COLUMNS}, NULL, 0 FROM ranked AS a
        {_CONCEPT_JOINS}
        WHERE a.first_rank = 1 AND a.attempted_at BETWEEN %s AND %s
        {_NEWEST_FIRST} LIMIT %s
    """
    pin_params = [part for pin in pins for part in pin]
    start_utc = since.astimezone(timezone.utc).replace(tzinfo=None)
    end_utc = now.astimezone(timezone.utc).replace(tzinfo=None)
    cursor.execute(sql, (user_id, user_id, *pin_params, start_utc, end_utc, limit))
    return _attempts(cursor)


def load_recent_misses(cursor, user_id: int, limit: int) -> list[Attempt]:
    """Return recent misses with the original answer and evidence of later recovery."""
    # For undated misses, a greater completion snapshot proves a subsequent
    # success even when the timestamps alone cannot establish their order.
    sql = f"""
        {_HISTORY}, recent_misses AS (
            SELECT * FROM history WHERE is_correct = 0
            ORDER BY attempted_at DESC, submission_key DESC LIMIT %s
        )
        {_COLUMNS},
            COALESCE(r.answer_json, CAST(q.choice_index AS CHAR)),
            EXISTS (
                SELECT 1 FROM history AS h
                WHERE h.project_slug = a.project_slug AND h.version = a.version
                    AND h.question_id = a.question_id AND h.is_correct = 1
                    AND (h.completed_after > a.completed_after OR
                         (h.attempted_at IS NOT NULL AND
                          (a.attempted_at IS NULL OR h.attempted_at > a.attempted_at)))
            )
        FROM recent_misses AS a
        LEFT JOIN quiz_attempts AS q ON a.source_id = 2 AND q.user_id = %s AND q.submission_key = a.submission_key
        LEFT JOIN project_responses AS r ON a.source_id = 3 AND r.user_id = %s AND r.submission_key = a.submission_key
        {_CONCEPT_JOINS}
        {_NEWEST_FIRST}
    """
    cursor.execute(sql, (user_id, user_id, limit, user_id, user_id))
    return _attempts(cursor)
