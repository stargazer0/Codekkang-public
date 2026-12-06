from contextlib import nullcontext
from datetime import datetime
import json
from pathlib import Path
from unittest.mock import Mock

from fastapi.testclient import TestClient
from pymysql.err import IntegrityError
import pytest

from backend.app.api import auth, insights
from backend.app.main import app


ORIGIN = "https://demo.test"
HEADERS = {"Origin": ORIGIN, "X-Codekkang-Request": "1"}
LEARNER = (42, "learner", "current-project", 3)
TERM = ("list-update", "리스트에 추가", "리스트의 끝에 값을 추가합니다.")
CONCEPT = {"id": TERM[0], "term": TERM[1], "definition": TERM[2]}


@pytest.fixture
def cursor(monkeypatch):
    value = Mock()
    monkeypatch.setattr(insights, "transaction", lambda: nullcontext(value))
    return value


@pytest.fixture
def client():
    with TestClient(app, base_url=ORIGIN) as http:
        yield http


@pytest.fixture
def learner(client):
    client.cookies.set(auth.SESSION_COOKIE, "x" * 43)
    return client


@pytest.mark.parametrize(("method", "path", "kwargs"), [
    ("GET", "/api/vocabulary", {}), ("GET", "/api/concept-dictionary", {}), ("GET", "/api/review", {}),
    ("PUT", "/api/vocabulary/list-update", {"json": {}, "headers": HEADERS}),
    ("PATCH", "/api/vocabulary/list-update", {"json": {"status": "MEMORIZED"}, "headers": HEADERS}),
])
def test_missing_session_denied(client, cursor, method, path, kwargs):
    assert client.request(method, path, **kwargs).status_code == 401
    cursor.execute.assert_not_called()


def test_save_requires_same_origin_json_and_rejects_identity_in_body(learner, cursor):
    path = "/api/vocabulary/list-update"
    assert learner.put(path, json={}).status_code == 403
    assert learner.put(path, json={}, headers={**HEADERS, "Origin": "https://other.test"}).status_code == 403
    assert learner.put(path, content="{}", headers=HEADERS).status_code == 415
    assert learner.put(path, json={"userId": 12}, headers=HEADERS).status_code == 422
    cursor.execute.assert_not_called()


def test_status_change_validates_origin_and_body(learner, cursor):
    path = "/api/vocabulary/list-update"
    body = {"status": "MEMORIZED"}
    assert learner.patch(path, json=body).status_code == 403
    assert learner.patch(path, json=body, headers={**HEADERS, "Origin": "https://other.test"}).status_code == 403
    assert learner.patch(path, content="{}", headers=HEADERS).status_code == 415
    for invalid in ({}, {"status": "DONE"}, {**body, "userId": 42}):
        assert learner.patch(path, json=invalid, headers=HEADERS).status_code == 422
    cursor.execute.assert_not_called()


def test_save_unknown_concept_never_writes(learner, cursor):
    cursor.fetchone.side_effect = [LEARNER, None]
    assert learner.put("/api/vocabulary/unknown", headers=HEADERS, json={}).status_code == 404
    assert all("INSERT" not in call.args[0] for call in cursor.execute.call_args_list)


def test_duplicate_save_returns_same_term_and_list_is_scoped(learner, cursor):
    cursor.fetchone.side_effect = [LEARNER, TERM, LEARNER, TERM, LEARNER]
    cursor.execute.side_effect = [None, None, None, None, None, IntegrityError(1062, "duplicate"), None, None]
    cursor.fetchall.return_value = [(*TERM, "REVIEW")]
    path = "/api/vocabulary/" + TERM[0]
    for _ in range(2):
        response = learner.put(path, headers=HEADERS, json={})
        assert response.status_code == 200 and response.json() == CONCEPT
        assert cursor.execute.call_args.args[1] == (LEARNER[0], TERM[0])
    response = learner.get("/api/vocabulary?userId=99")
    assert response.json() == {"items": [{**CONCEPT, "section": "python", "status": "REVIEW"}]}
    assert response.headers["cache-control"] == "no-store"
    sql, parameters = cursor.execute.call_args.args
    assert "WHERE v.user_id = %s" in sql and parameters == (LEARNER[0],)


def _miss(slug, version, question, concept, key, day, answer, recovered):
    return (slug, version, question, question + "-step", *concept, key, False,
            datetime(2026, 1, day) if day else None, json.dumps(answer), recovered)


def _document():
    quizzes = [
        {"id": "fill", "kind": "blank", "prompt": "메서드를 쓰세요.", "answer": "hidden-canonical-answer"},
        {"id": "order", "kind": "order", "prompt": "순서를 정하세요.", "choices": ["둘째", "첫째"], "answer": [1, 0]},
    ]
    return (json.dumps({"title": "이전 교육과정", "steps": [
        {"id": q["id"] + "-step", "title": q["id"] + " 단계", "hint": "이전 힌트", "quiz": q} for q in quizzes
    ]}),)


def test_review_preserves_pinned_answers_groups_and_only_marks_proven_recovery(learner, cursor):
    sum_term = ("sum", "합계", "합을 구합니다.")
    cursor.fetchall.side_effect = [[
        _miss("archived", 1, "fill", TERM, "7", 7, "wrong-again", False),
        _miss("archived", 1, "order", TERM, "5", 5, [0, 1], False),
        _miss("archived", 1, "fill", TERM, "4", 4, "extend", True),
        _miss("lunch", 1, "price", sum_term, "1", None, 0, True),
    ], [("price", "점심값", "가격", "계산해 보세요.", "합은?", '["4500원","7500원"]')]]
    cursor.fetchone.side_effect = [LEARNER, _document(), None]
    response = learner.get("/api/review?userId=99")
    assert response.status_code == 200 and response.headers["cache-control"] == "no-store"
    history, archived, lunch, legacy = [c.args for c in cursor.execute.call_args_list[1:]]
    assert history[1] == (LEARNER[0], LEARNER[0], insights.REVIEW_LIMIT, LEARNER[0], LEARNER[0])
    assert archived[1] == ("archived", 1) and lunch[1] == legacy[1] == ("lunch", 1)
    assert "hidden-canonical-answer" not in response.text
    first, second = response.json()["groups"]
    assert first["concept"] == CONCEPT and first["wrongCount"] == 3
    retry, ordered, earlier = first["items"]
    assert retry["submittedAnswer"] == "wrong-again" and not retry["recovered"]
    assert ordered["submittedAnswer"] == "둘째\n첫째" and not ordered["recovered"]
    assert earlier == {
        "projectSlug": "archived", "version": 1, "projectTitle": "이전 교육과정", "stepId": "fill-step",
        "stepTitle": "fill 단계", "questionId": "fill", "prompt": "메서드를 쓰세요.", "hint": "이전 힌트",
        "submittedAnswer": "extend", "attemptedAt": "2026-01-04T00:00:00Z", "recovered": True,
    }
    assert second["concept"]["id"] == "sum" and second["wrongCount"] == 1
    legacy_item, = second["items"]
    assert legacy_item["attemptedAt"] is None and legacy_item["submittedAnswer"] == "4500원" and legacy_item["recovered"]


def test_learner_without_misses_has_an_empty_review(learner, cursor):
    cursor.fetchone.return_value = LEARNER
    cursor.fetchall.return_value = []
    assert learner.get("/api/review").json() == {"groups": []}


def test_review_includes_credit_from_the_attempted_course_version(learner, cursor):
    path = Path(__file__).resolve().parents[2] / "content/projects/exercism-darts-v1.json"
    course = json.loads(path.read_text(encoding="utf-8"))
    question = course["steps"][0]["quiz"]
    cursor.fetchall.return_value = [_miss(course["slug"], 1, question["id"], TERM, "2", 2, "-", False)]
    cursor.fetchone.side_effect = [LEARNER, (json.dumps(course),)]
    item, = learner.get("/api/review").json()["groups"][0]["items"]
    assert item["attribution"] == course["attribution"]
    assert item["prompt"] == question["prompt"] and "answer" not in item
    assert cursor.execute.call_args.args[1] == (course["slug"], 1)
