from contextlib import nullcontext
from hashlib import sha256
from unittest.mock import Mock
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from backend.app import learning, passwords
from backend.app.api import auth
from backend.app.main import app


HEADERS = {"Origin": "https://demo.test", "X-Codekkang-Request": "1"}
LOGIN = {"username": "learner", "password": "demo test password"}
ACCOUNT = {"username": "learner", "projectSlug": "demo"}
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
    cursor.fetchone.side_effect = [(7, "learner", encoded, "demo"), None]
    wrong = client.post("/api/auth/login", json={**LOGIN, "password": "wrong"}, headers=HEADERS)
    unknown = client.post("/api/auth/login", json={**LOGIN, "username": "absent"}, headers=HEADERS)
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()
    assert "set-cookie" not in wrong.headers


def test_login_replaces_existing_session_and_logout_deletes_its_hash(client, cursor, encoded):
    client.cookies.set(auth.SESSION_COOKIE, TOKEN, domain="demo.test", path="/")
    cursor.fetchone.side_effect = [(7, "learner", encoded, "demo"), LEARNER_ROW]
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
        LEARNER_ROW,
        ("Project", "first", "First step", "code", "concept", "hint", "quiz-one",
         "Question?", '["A", "B"]', 100),
    ]
    response = client.get("/api/projects/demo")
    assert response.status_code == 200
    assert response.json() == {
        "slug": "demo", "version": 1, "title": "Project",
        "step": {"id": "first", "title": "First step", "code": "code", "concept": "concept", "hint": "hint"},
        "quiz": {"id": "quiz-one", "prompt": "Question?", "choices": ["A", "B"]},
        "progress": {"score": 100, "completed": 1, "total": 1},
    }
    assert cursor.execute.call_args.args[1] == (7, "demo", 1)


@pytest.mark.parametrize(("index", "old_score", "correct", "score"), [
    (0, 0, False, 0), (1, 0, True, 100), (0, 100, False, 100), (1, 100, True, 100),
])
def test_attempt_records_outcome_and_preserves_earned_credit(client, cursor, index, old_score, correct, score):
    client.cookies.set(auth.SESSION_COOKIE, TOKEN)
    cursor.fetchone.side_effect = [LEARNER_ROW, None, ("first", 2, 1, old_score)]
    response = client.post("/api/quiz-attempts", json={**ATTEMPT, "choiceIndex": index}, headers=HEADERS)
    assert response.status_code == 200
    assert response.json() == {"correct": correct, "progress": {"score": score, "completed": int(score == 100), "total": 1}}
    writes = cursor.execute.call_args_list[-2:]
    assert writes[0].args[1] == (7, ATTEMPT["submissionKey"], "demo", 1, "quiz-one", index, correct, score)
    assert writes[1].args[1] == (7, "demo", 1, "first", score)


def test_exact_replay_uses_the_recorded_progress_and_reused_key_conflicts(client, cursor):
    client.cookies.set(auth.SESSION_COOKIE, TOKEN)
    prior = ("demo", 1, "quiz-one", 0, 0, 0)
    cursor.fetchone.side_effect = [LEARNER_ROW, prior, LEARNER_ROW, prior]
    repeated = client.post("/api/quiz-attempts", json={**ATTEMPT, "choiceIndex": 0}, headers=HEADERS)
    assert repeated.json() == {"correct": False, "progress": {"score": 0, "completed": 0, "total": 1}}
    assert client.post("/api/quiz-attempts", json=ATTEMPT, headers=HEADERS).status_code == 409
    assert cursor.execute.call_count == 4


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
    cursor.fetchone.side_effect = [LEARNER_ROW, None, question]
    response = client.post("/api/quiz-attempts", json={**ATTEMPT, **patch}, headers=HEADERS)
    assert response.status_code == expected
    assert all(call.args[0].lstrip().startswith("SELECT") for call in cursor.execute.call_args_list)
