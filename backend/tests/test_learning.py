from contextlib import nullcontext
import json
from hashlib import sha256
from pathlib import Path
from unittest.mock import Mock
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from backend.app import learning, passwords
from backend.app.api import auth
from backend.app.main import app


HEADERS = {"Origin": "https://demo.test", "X-Codekkang-Request": "1"}
LOGIN = {"username": "learner", "password": "demo test password"}
ACCOUNT = {"id": 7, "username": "learner", "projectSlug": "demo", "nickname": "learner",
           "role": "user", "is_admin": False, "created_at": None}
LEARNER_ROW = (7, "learner", "demo", 1)
TOKEN = "t" * 43
ATTEMPT = {
    "projectSlug": "demo", "version": 1, "questionId": "quiz-one",
    "choiceIndex": 1, "submissionKey": str(uuid4()),
}


@pytest.fixture
def client():
    with TestClient(app, base_url="https://demo.test") as test_client:
        yield test_client


@pytest.fixture
def cursor(monkeypatch):
    cursor = Mock()
    monkeypatch.setattr(learning, "_record_answer", lambda c, u, b, correct, progress, *args:
                        learning.QuizResult(correct=correct, progress=progress))
    for module in (auth, learning):
        monkeypatch.setattr(module, "transaction", lambda: nullcontext(cursor))
    return cursor


@pytest.fixture(scope="module")
def encoded():
    return passwords.hash_password(LOGIN["password"])


def test_password_is_salted_and_checked_against_fixed_work_factors(encoded, monkeypatch):
    assert passwords.hash_password(LOGIN["password"]) != encoded
    assert passwords.verify_password(LOGIN["password"], encoded)
    assert not passwords.verify_password("incorrect", encoded)
    digest = Mock(side_effect=AssertionError("Invalid data must be rejected before hashing"))
    monkeypatch.setattr(passwords, "_digest", digest)
    for malformed in (encoded.replace("32768", "99999"), "invalid", encoded + "a"):
        assert not passwords.verify_password("password", malformed)
    assert not passwords.verify_password("x" * 257, encoded)


@pytest.mark.parametrize(("route", "body"), [
    ("/api/auth/login", LOGIN), ("/api/auth/logout", {}), ("/api/quiz-attempts", ATTEMPT),
])
def test_mutations_check_origin_custom_header_and_json(client, cursor, route, body):
    assert client.post(route, json=body).status_code == 403
    for origin in ("null", "https://other.test", "http://demo.test", "https://demo.test.other.test"):
        assert client.post(route, json=body, headers={**HEADERS, "Origin": origin}).status_code == 403
    assert client.post(
        route, content="{}", headers={**HEADERS, "Content-Type": "text/plain"},
    ).status_code == 415
    cursor.execute.assert_not_called()


def test_invalid_login_payload_never_echoes_password(client, cursor):
    supplied = "private-value-" * 20
    response = client.post("/api/auth/login", json={**LOGIN, "password": supplied}, headers=HEADERS)
    assert response.status_code == 422
    assert "private-value" not in response.text
    cursor.execute.assert_not_called()


def test_wrong_password_or_unknown_user_return_same_error(client, cursor, encoded):
    cursor.fetchone.side_effect = [(7, "learner", encoded, "demo", 1, None, "user", None, "active", None, None), None]
    wrong = client.post("/api/auth/login", json={**LOGIN, "password": "wrong"}, headers=HEADERS)
    unknown = client.post("/api/auth/login", json={**LOGIN, "username": "absent"}, headers=HEADERS)
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()
    assert "set-cookie" not in wrong.headers


def test_login_replaces_existing_session_and_logout_deletes_its_hash(client, cursor, encoded):
    client.cookies.set(auth.SESSION_COOKIE, TOKEN, domain="demo.test", path="/")
    cursor.fetchone.side_effect = [(7, "learner", encoded, "demo", 1, None, "user", None, "active", None, None), LEARNER_ROW]
    login = client.post("/api/auth/login", json=LOGIN, headers=HEADERS)
    assert login.status_code == 200
    assert login.json() == ACCOUNT
    cookie = login.headers["set-cookie"].lower()
    for attribute in ("httponly", "secure", "samesite=lax", "path=/", "max-age="):
        assert attribute in cookie
    assert "domain=" not in cookie
    assert login.headers["cache-control"] == "no-store"
    raw = login.cookies[auth.SESSION_COOKIE]
    assert raw != TOKEN
    replaced = cursor.execute.call_args_list[1].args
    assert replaced[1] == (sha256(TOKEN.encode()).hexdigest(),)
    session_hash = sha256(raw.encode()).hexdigest()
    assert cursor.execute.call_args.args[1] == (session_hash, 7, auth.SESSION_SECONDS)
    assert client.get("/api/auth/me").json() == ACCOUNT
    logout = client.post("/api/auth/logout", json={}, headers=HEADERS)
    assert logout.status_code == 204 and logout.content == b""
    assert cursor.execute.call_args.args[1] == (session_hash,)
    assert auth.SESSION_COOKIE not in client.cookies
    assert client.get("/api/auth/me").status_code == 401


@pytest.mark.parametrize("path", ["/api/auth/me", "/api/projects/demo"])
def test_missing_session_denied_without_querying_database(client, cursor, path):
    assert client.get(path).status_code == 401
    cursor.execute.assert_not_called()


def test_inactive_session_and_other_project_are_denied(client, cursor):
    client.cookies.set(auth.SESSION_COOKIE, TOKEN)
    cursor.fetchone.side_effect = [None, LEARNER_ROW]
    assert client.get("/api/projects/demo").status_code == 401
    assert client.get("/api/projects/another").status_code == 404
    assert cursor.execute.call_count == 2


def test_project_contains_only_public_quiz_fields_and_scoped_progress(client, cursor):
    client.cookies.set(auth.SESSION_COOKIE, TOKEN)
    cursor.fetchone.side_effect = [
        LEARNER_ROW, None,
        ("Project", "first", "First step", "code", "concept", "hint", "quiz-one",
         "Question?", '["A", "B"]', 100),
        ("my-term", "Term", "Definition"),
    ]
    response = client.get("/api/projects/demo")
    assert response.status_code == 200
    assert response.json() == {
        "slug": "demo", "version": 1, "title": "Project", "isSample": True, "stepNumber": 1,
        "step": {"id": "first", "title": "First step", "code": "code", "concept": "concept", "hint": "hint",
                 "vocabulary": {"id": "my-term", "term": "Term", "definition": "Definition"}},
        "quiz": {"id": "quiz-one", "kind": "choice", "prompt": "Question?", "choices": ["A", "B"]},
        "explanation": None,
        "progress": {"score": 100, "completed": 1, "total": 1},
    }
    assert cursor.execute.call_args_list[-2].args[1] == (7, "demo", 1)


@pytest.mark.parametrize(("index", "old_score", "correct", "score"), [
    (0, 0, False, 0), (1, 0, True, 100), (0, 100, False, 100), (1, 100, True, 100),
])
def test_attempt_records_outcome_and_preserves_earned_credit(client, cursor, index, old_score, correct, score):
    client.cookies.set(auth.SESSION_COOKIE, TOKEN)
    cursor.fetchone.side_effect = [LEARNER_ROW, None, None, ("first", 2, 1, old_score)]
    response = client.post("/api/quiz-attempts", json={**ATTEMPT, "choiceIndex": index}, headers=HEADERS)
    assert response.status_code == 200
    assert response.json() == {"correct": correct, "progress": {"score": score, "completed": int(score == 100), "total": 1}}
    writes = cursor.execute.call_args_list[-2:]
    assert writes[0].args[1] == (7, ATTEMPT["submissionKey"], "demo", 1, "quiz-one", index, correct, score)
    assert writes[1].args[1] == (7, "demo", 1, "first", score)


def test_exact_replay_uses_the_recorded_progress_and_reused_key_conflicts(client, cursor):
    client.cookies.set(auth.SESSION_COOKIE, TOKEN)
    prior = ("demo", 1, "quiz-one", 0, 0, 0)
    cursor.fetchone.side_effect = [LEARNER_ROW, None, prior, LEARNER_ROW, None, prior]
    repeated = client.post("/api/quiz-attempts", json={**ATTEMPT, "choiceIndex": 0}, headers=HEADERS)
    assert repeated.json() == {"correct": False, "progress": {"score": 0, "completed": 0, "total": 1}}
    assert client.post("/api/quiz-attempts", json=ATTEMPT, headers=HEADERS).status_code == 409
    assert cursor.execute.call_count == 6


@pytest.mark.parametrize(("patch", "question", "expected"), [
    ({"projectSlug": "another"}, None, 404),
    ({"version": 2}, None, 404),
    ({"questionId": "unknown"}, None, 404),
    ({"choiceIndex": 2}, ("first", 2, 1, 0), 422),
    ({"choiceIndex": True}, None, 422),
    ({"choiceIndex": -1}, None, 422),
    ({"submissionKey": "invalid"}, None, 422),
    ({"userId": 9}, None, 422),
])
def test_invalid_submissions_never_write(client, cursor, patch, question, expected):
    client.cookies.set(auth.SESSION_COOKIE, TOKEN)
    cursor.fetchone.side_effect = [LEARNER_ROW, None, None, question]
    response = client.post("/api/quiz-attempts", json={**ATTEMPT, **patch}, headers=HEADERS)
    assert response.status_code == expected
    assert all(call.args[0].lstrip().startswith("SELECT") for call in cursor.execute.call_args_list)


QUIZZES = [
    {"id": "choose", "kind": "choice", "prompt": "Choose one", "choices": ["A", "B"], "answer": 0},
    {"id": "fill", "kind": "blank", "prompt": "Fill in", "answer": "append"},
    {"id": "arrange", "kind": "order", "prompt": "Arrange", "choices": ["C", "A", "B"], "answer": [1, 2, 0]},
]
COURSE = (json.dumps({
    "slug": "demo", "version": 1, "title": "Sample", "isSample": True,
    "steps": [{"id": q["id"] + "-step", "title": q["id"], "code": "# sample", "concept": "concept",
               "hint": "hint", "quiz": q} for q in QUIZZES],
}),)


@pytest.mark.parametrize(("completed", "step_number", "correct_total"), [
    ([], 1, 0), (["choose-step"], 2, 33),
    (["choose-step", "fill-step"], 3, 66), (["choose-step", "fill-step", "arrange-step"], 3, 100),
])
def test_course_reads_pinned_document_and_resumes_first_incomplete(client, cursor, completed, step_number, correct_total):
    client.cookies.set(auth.SESSION_COOKIE, TOKEN)
    cursor.fetchone.side_effect = [LEARNER_ROW, COURSE, None]
    cursor.fetchall.return_value = [(s,) for s in completed]
    response = client.get("/api/projects/demo")
    assert response.status_code == 200
    data = response.json()
    assert data["stepNumber"] == step_number and data["version"] == 1 and data["isSample"]
    assert "nextLevel" not in data
    quiz = QUIZZES[step_number - 1]
    assert data["quiz"] == {"kind": quiz["kind"], "id": quiz["id"], "prompt": quiz["prompt"],
                            "choices": quiz.get("choices", [])}
    assert set(data["step"]) == {"id", "title", "code", "concept", "hint", "vocabulary"}
    assert data["progress"] == {"score": correct_total, "completed": len(completed), "total": 3}
    assert cursor.execute.call_args_list[1].args[1] == ("demo", 1)
    assert cursor.execute.call_args_list[2].args[1] == (7, "demo", 1)


@pytest.mark.parametrize(("question", "answer_fields", "completed", "correct", "score"), [
    ("choose", {"choiceIndex": 0}, [], True, 33),
    ("choose", {"choiceIndex": 1}, ["choose-step", "fill-step"], False, 66),
    ("fill", {"answer": "  append\n"}, ["choose-step"], True, 66),
    ("fill", {"answer": "Append"}, ["choose-step"], False, 33),
    ("fill", {"answer": "ap pend"}, ["choose-step"], False, 33),
    ("arrange", {"answer": [2, 1, 0]}, ["choose-step", "fill-step"], False, 66),
    ("arrange", {"answer": [1, 2, 0]}, ["choose-step", "fill-step"], True, 100),
])
def test_course_grades_typed_answers_and_stores_result_snapshot(
    client, cursor, question, answer_fields, completed, correct, score,
):
    client.cookies.set(auth.SESSION_COOKIE, TOKEN)
    cursor.fetchone.side_effect = [LEARNER_ROW, COURSE, None]
    cursor.fetchall.return_value = [(s,) for s in completed]
    body = {"projectSlug": "demo", "version": 1, "questionId": question,
            "submissionKey": str(uuid4()), **answer_fields}
    response = client.post("/api/quiz-attempts", json=body, headers=HEADERS)
    assert response.status_code == 200
    count = len(completed) + int(correct)
    assert response.json() == {"correct": correct, "progress": {"score": score, "completed": count, "total": 3}}
    assert "FOR UPDATE" in cursor.execute.call_args_list[0].args[0]
    last_query, params = cursor.execute.call_args.args
    assert "INSERT INTO project_responses" in last_query
    assert params[:5] == (7, body["submissionKey"], "demo", 1, question)
    assert json.loads(params[5]) == next(iter(answer_fields.values()))
    assert params[6:] == (correct, score, count, 3)


@pytest.mark.parametrize(("question", "answer_fields", "status"), [
    ("choose", {"answer": 0}, 422), ("choose", {"choiceIndex": 0, "answer": "a"}, 422),
    ("choose", {"choiceIndex": 2}, 422), ("choose", {"choiceIndex": "0"}, 422),
    ("fill", {"answer": " "}, 422), ("fill", {"answer": "x" * 256}, 422), ("fill", {"choiceIndex": 0}, 422),
    ("arrange", {"answer": [1, 1, 0]}, 422), ("arrange", {"answer": [1, 2]}, 422),
    ("arrange", {"answer": [1, 2, 3]}, 422), ("arrange", {"answer": [1, 2, False]}, 422),
    ("arrange", {"answer": ["1", 2, 0]}, 422), ("arrange", {"answer": [1, 2, 0]}, 409),
    ("unknown", {"answer": "x"}, 404),
])
def test_course_rejects_invalid_or_out_of_sequence_answers(client, cursor, question, answer_fields, status):
    client.cookies.set(auth.SESSION_COOKIE, TOKEN)
    cursor.fetchone.side_effect = [LEARNER_ROW, COURSE, None]
    completed = [] if status == 409 else ["choose-step", "fill-step"]
    cursor.fetchall.return_value = [(s,) for s in completed]
    response = client.post("/api/quiz-attempts", headers=HEADERS, json={
        "projectSlug": "demo", "version": 1, "questionId": question, "submissionKey": str(uuid4()), **answer_fields,
    })
    assert response.status_code == status
    assert all(call.args[0].lstrip().startswith("SELECT") for call in cursor.execute.call_args_list)


def test_course_replays_original_snapshot_and_detects_changed_intent(client, cursor):
    client.cookies.set(auth.SESSION_COOKIE, TOKEN)
    prior = ("demo", 1, "fill", json.dumps("append"), True, 66, 2, 3)
    cursor.fetchone.side_effect = [LEARNER_ROW, COURSE, prior, LEARNER_ROW, COURSE, prior]
    body = {"projectSlug": "demo", "version": 1, "questionId": "fill", "submissionKey": str(uuid4()), "answer": "append"}
    result = client.post("/api/quiz-attempts", json=body, headers=HEADERS)
    assert result.json() == {"correct": True, "progress": {"score": 66, "completed": 2, "total": 3}}
    assert client.post("/api/quiz-attempts", json={**body, "answer": "extend"}, headers=HEADERS).status_code == 409
    cursor.fetchall.assert_not_called()
    assert all(call.args[0].lstrip().startswith("SELECT") for call in cursor.execute.call_args_list)


def test_licensed_project_exposes_the_credit_of_its_pinned_version(client, cursor):
    credit = dict(provider="Exercism", title="Darts", url="https://example.org/darts",
                  revision="pinned", license="MIT", licenseUrl="https://example.org/LICENSE",
                  noticeUrl="/static/licenses/exercism-mit.txt", changes="한국어 빈칸 문제로 각색")
    doc = dict(json.loads(COURSE[0]), isSample=False, nextLevel="BEGINNER", attribution=credit)
    client.cookies.set(auth.SESSION_COOKIE, TOKEN)
    cursor.fetchone.side_effect = [LEARNER_ROW, (json.dumps(doc),), None]
    cursor.fetchall.return_value = []
    data = client.get("/api/projects/demo?version=1").json()
    assert data["attribution"] == credit
    assert "answer" not in data["quiz"]


def test_function_project_shows_only_starter_and_grades_the_saved_version(client, cursor):
    filename = Path(__file__).resolve().parents[2] / "content/projects/sample-delivery-fee-v1.json"
    doc = json.loads(filename.read_text(encoding="utf-8"))
    quiz = doc["steps"][0]["quiz"]
    row = (7, "learner", doc["slug"], doc["version"])
    stored = (json.dumps(doc),)
    client.cookies.set(auth.SESSION_COOKIE, TOKEN)
    cursor.fetchone.side_effect = [row, stored, None]
    cursor.fetchall.return_value = []
    response = client.get(f"/api/projects/{doc['slug']}")
    assert response.status_code == 200
    assert response.json()["nextLevel"] == "INTERMEDIATE"
    assert response.json()["quiz"] == {
        "id": quiz["id"], "kind": "function", "prompt": quiz["prompt"],
        "starterCode": "def delivery_fee(amount):\n    pass",
    }
    body = {"projectSlug": doc["slug"], "version": doc["version"], "questionId": quiz["id"],
            "submissionKey": str(uuid4()), "answer": "def delivery_fee(amount):\n    return 0"}
    cursor.fetchone.side_effect = [row, stored, None]
    wrong = client.post("/api/quiz-attempts", json=body, headers=HEADERS)
    assert wrong.json() == {"correct": False, "progress": {"completed": 0, "total": 1, "score": 0}}
    cursor.fetchone.side_effect = [row, stored, None]
    correct_source = "def delivery_fee(amount):\n    return 0 if amount >= 30000 else 3000"
    body = {**body, "submissionKey": str(uuid4()), "answer": correct_source}
    result = client.post("/api/quiz-attempts", json=body, headers=HEADERS)
    assert result.json() == {"correct": True, "progress": {"completed": 1, "total": 1, "score": 100}}
    assert json.loads(cursor.execute.call_args.args[1][5]) == correct_source
    cursor.execute.reset_mock()
    prior = (doc["slug"], doc["version"], quiz["id"], json.dumps(correct_source), 1, 100, 1, 1)
    cursor.fetchone.side_effect = [row, stored, prior]
    assert client.post("/api/quiz-attempts", json=body, headers=HEADERS).json() == result.json()
    assert all(call.args[0].lstrip().startswith("SELECT") for call in cursor.execute.call_args_list)
