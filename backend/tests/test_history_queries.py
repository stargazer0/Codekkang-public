"""Exercise the window, recovery and user scoping SQL on a small in-memory database."""

from contextlib import closing
from datetime import datetime, timezone
import json
import sqlite3

import pytest

from backend.app.history import load_recent_first_attempts, load_recent_misses


class HistoryCursor:
    """Adapt placeholders and DATETIME values to the MariaDB driver's conventions."""

    def __init__(self, db):
        self.cursor = db.cursor()

    def execute(self, sql, params):
        self.cursor.execute(sql.replace("%s", "?"), tuple(
            value.isoformat(" ") if isinstance(value, datetime) else value for value in params
        ))

    def fetchall(self):
        return [
            (*row[:9], datetime.fromisoformat(row[9]) if row[9] else None, *row[10:])
            for row in self.cursor.fetchall()
        ]


@pytest.fixture
def history():
    with closing(sqlite3.connect(":memory:")) as db:
        db.executescript("""
            CREATE TABLE quiz_attempts (user_id, project_slug, version, question_id, submission_key,
                                        is_correct, attempted_at, score_after, choice_index);
            CREATE TABLE project_responses (user_id, project_slug, version, question_id, submission_key,
                                            is_correct, attempted_at, completed_after, answer_json);
            CREATE TABLE step_concepts (project_slug, version, step_id, question_id, concept_id,
                                        PRIMARY KEY(project_slug, version, question_id));
            CREATE TABLE concepts (concept_id PRIMARY KEY, title, description);
            INSERT INTO concepts VALUES ('list', '리스트', '목록 개념');
        """)
        def add(key, question, day, correct, completed=0, *, user=1, slug="course", version=1, answer="answer"):
            stamp = datetime(2026, 1, day).isoformat(" ") if day else None
            db.execute("INSERT OR IGNORE INTO step_concepts VALUES (?, ?, ?, ?, 'list')",
                       (slug, version, "step-" + question, question))
            fields = (user, slug, version, question, str(key), int(correct), stamp)
            if slug == "legacy":
                db.execute("INSERT INTO quiz_attempts VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                           (*fields, completed * 100, int(answer)))
            else:
                db.execute("INSERT INTO project_responses VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                           (*fields, completed, json.dumps(answer)))
        yield HistoryCursor(db), add


def test_earliest_question_is_selected_before_dates_limits_and_retry_spam(history):
    cursor, add = history
    add(1, "undated", None, False)
    add(2, "undated", 27, True)
    add(3, "stale", 1, False)
    add(4, "stale", 27, True)
    add(5, "fill", 8, False)
    add(6, "sum", 9, True, slug="legacy", answer=2)
    add(7, "extra", 10, True)
    add(8, "other-level", 29, True, version=2)
    add(9, "private", 29, True, user=42)
    add(10, "future", 31, True)
    for key in range(30):
        add(100 + key, "fill", 28, True)
    pins = {("course", 1), ("legacy", 1)}
    dates = (datetime(2026, 1, 2, tzinfo=timezone.utc), datetime(2026, 1, 30, tzinfo=timezone.utc))
    firsts = load_recent_first_attempts(cursor, 1, pins, *dates, 8)
    assert [(a.question_id, a.correct) for a in firsts] == [("extra", True), ("sum", True), ("fill", False)]
    assert all(a.answer is None and a.attempted_at.tzinfo == timezone.utc for a in firsts)
    assert [a.question_id for a in load_recent_first_attempts(cursor, 1, pins, *dates, 2)] == ["extra", "sum"]
    assert load_recent_first_attempts(cursor, 1, [], *dates, 8) == []


def test_recent_misses_use_only_later_success_on_same_user_question_and_version(history):
    cursor, add = history
    add("old", "fill", 5, False, answer="extend")
    add("success", "fill", 6, True, 1)
    add("new", "fill", 7, False, 1, answer="re-try")
    add("foreign", "fill", 9, True, 1, user=2)
    add("new-version", "fill", 9, True, 2, version=2)
    add("other-q", "other", 9, True, 2)
    add("order", "sort", 8, False, 1, answer=[1, 0])
    add("hidden", "private", 10, False, user=2, answer="other learner")
    add("old-demo", "sum", None, False, slug="legacy", answer=0)
    add("ok-demo", "sum", None, True, 1, slug="legacy", answer=1)
    add("new-demo", "sum", None, False, 1, slug="legacy", answer=2)
    misses = load_recent_misses(cursor, 1, 20)
    assert [(a.submission_key, a.answer, a.recovered) for a in misses] == [
        ("order", [1, 0], False), ("new", "re-try", False), ("old", "extend", True),
        ("old-demo", 0, True), ("new-demo", 2, False),
    ]
    assert [a.submission_key for a in load_recent_misses(cursor, 1, 2)] == ["order", "new"]
    assert load_recent_misses(cursor, 99, 20) == []
