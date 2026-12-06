from contextlib import closing, contextmanager
import sqlite3
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from backend.app import level_check
from backend.app.api.auth import SESSION_COOKIE
from backend.app.main import app


PATH = "/api/recommendations/level-check"
HEADERS = {"X-Codekkang-Request": "1"}
PARTIAL = "def hamming_distance(left, right):\n    return 0"
CORRECT = """def hamming_distance(left, right):
    count = 0
    for i in range(len(left)):
        if left[i] != right[i]:
            count += 1
    return count"""


class Cursor(sqlite3.Cursor):
    def execute(self, query, params=()):
        if query.startswith("SET TRANSACTION"):
            return self
        return super().execute(query.replace("%s", "?"), params)


@pytest.fixture
def api(monkeypatch):
    with closing(sqlite3.connect(":memory:", check_same_thread=False)) as db, TestClient(app) as web:
        db.execute("""CREATE TABLE level_check_attempts (
            attempt_id INTEGER PRIMARY KEY, user_id INTEGER, submission_key TEXT, exercise_version TEXT,
            submitted_code TEXT, passed INTEGER, total INTEGER, UNIQUE(user_id, submission_key)
        )""")

        @contextmanager
        def transaction():
            with db, closing(db.cursor(factory=Cursor)) as cursor:
                yield cursor

        learner = SimpleNamespace(id=17, slug="existing")
        monkeypatch.setattr(level_check, "transaction", transaction)
        monkeypatch.setattr(level_check, "current_learner", lambda *args, **kwargs: learner)
        web.cookies.set(SESSION_COOKIE, "a" * 43)
        yield web, db, learner


def attempt(code):
    return {"version": level_check.EXERCISE["version"], "code": code, "submissionKey": str(uuid4())}


def test_level_check_requires_session_origin_and_existing_placement(api):
    web, db, learner = api
    body = attempt(CORRECT)
    learner.slug = None
    assert web.get(PATH).status_code == 409
    assert web.post(PATH, json=body, headers=HEADERS).status_code == 409
    assert web.post(PATH, json=body).status_code == 403
    assert web.post(PATH, json=body, headers={**HEADERS, "Origin": "https://other.test"}).status_code == 403
    web.cookies.clear()
    assert web.get(PATH).status_code == 401
    assert web.post(PATH, json=body, headers=HEADERS).status_code == 401
    assert db.execute("SELECT COUNT(*) FROM level_check_attempts").fetchone() == (0,)


def test_form_and_validation_keep_private_cases_and_student_code_out_of_responses(api):
    web, _, _ = api
    form = web.get(PATH).json()
    assert set(form) == {"version", "title", "prompt", "starterCode", "attribution", "result"}
    assert (form["attribution"]["title"], form["attribution"]["license"]) == ("Hamming", "MIT")
    assert form["result"] is None
    assert form["starterCode"].startswith("def hamming_distance(")
    assert all(case not in str(form) for case in level_check.EXERCISE["tests"])
    response = web.post(PATH, json={**attempt(CORRECT), "qualified": True}, headers=HEADERS)
    assert response.status_code == 422
    assert "hamming_distance" not in response.text


def test_retry_retains_original_grade_and_correct_alternative_qualifies_once(api):
    web, db, learner = api
    wrong = attempt(PARTIAL)

    def submit(body):
        return web.post(PATH, json=body, headers=HEADERS)

    partial = {"version": wrong["version"], "passed": 2, "total": 6, "qualified": False}
    complete = {**partial, "passed": 6, "qualified": True}
    assert submit(wrong).json() == partial
    assert submit(wrong).json() == partial
    assert submit({**wrong, "code": CORRECT}).status_code == 409
    assert submit({**attempt(CORRECT), "version": "retired"}).status_code == 409
    right = attempt(CORRECT)
    assert submit(right).json() == complete
    assert submit(right).json() == complete
    assert submit(wrong).json() == partial
    assert submit(attempt(PARTIAL)).status_code == 409
    assert web.get(PATH).json()["result"] == complete
    assert db.execute("SELECT passed, total FROM level_check_attempts ORDER BY attempt_id").fetchall() == [(2, 6), (6, 6)]
    learner.id = 18
    assert web.get(PATH).json()["result"] is None
    assert submit(wrong).json() == partial


def test_syntax_error_is_graded_and_unsupported_syntax_is_rejected(api):
    web, db, _ = api
    broken = attempt("def hamming_distance(left, right)\n    return 1")
    response = web.post(PATH, json=broken, headers=HEADERS)
    assert response.status_code == 200
    assert response.json() == {"version": broken["version"], "passed": 0, "total": 6, "qualified": False}
    unsupported = attempt("def hamming_distance(left, right):\n    return {c for c in left}")
    response = web.post(PATH, json=unsupported, headers=HEADERS)
    assert response.status_code == 422
    assert "hamming_distance" not in response.text
    assert db.execute("SELECT COUNT(*) FROM level_check_attempts").fetchone() == (1,)


def test_passing_the_previous_form_remains_valid_after_switching_to_hamming(api):
    web, db, learner = api
    key = str(uuid4())
    db.execute("INSERT INTO level_check_attempts VALUES (1, ?, ?, ?, ?, 6, 6)",
               (learner.id, key, "count-at-least-v1", "saved submission"))
    current = web.get(PATH).json()
    assert current["version"] == "exercism-hamming-v1"
    assert current["result"] == {"version": "count-at-least-v1", "passed": 6, "total": 6, "qualified": True}
    replay = {"submissionKey": key, "version": "count-at-least-v1", "code": "saved submission"}
    assert web.post(PATH, json=replay, headers=HEADERS).json() == current["result"]
    assert web.post(PATH, json=attempt(CORRECT), headers=HEADERS).status_code == 409
