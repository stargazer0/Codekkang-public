from contextlib import nullcontext
import json
from types import SimpleNamespace
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from backend.app.api import coursework
from backend.app.main import app


HEADERS = {"X-Codekkang-Request": "1", "Content-Type": "application/json"}
SUBMIT = f"/api/coursework/{uuid4()}/submit"


@pytest.mark.parametrize(("method", "path", "body"), [
    ("GET", "/api/coursework/current", None),
    ("GET", "/api/coursework/concepts", None),
    ("GET", "/api/coursework/focus-concepts", None),
    ("PUT", "/api/coursework/focus-concepts", {"learner_id": 31, "concepts": []}),
    ("POST", "/api/coursework/generate", {"concept": "auto"}),
    ("POST", SUBMIT, {"code": "def f(): return 2"}),
])
def test_requires_learner_session(method, path, body):
    with TestClient(app) as client:
        response = client.request(method, path, json=body, headers=HEADERS)
    assert response.status_code == 401


def test_submission_rejects_client_grading_evidence_privately():
    with TestClient(app) as client:
        response = client.post(SUBMIT, json={"code": "my private code", "run_result": "forged result"},
                               headers=HEADERS)
    assert response.status_code == 422
    assert "forged result" not in response.text and "my private code" not in response.text


def test_generation_requires_same_origin_request_marker():
    with TestClient(app) as client:
        response = client.post("/api/coursework/generate", json={},
                               headers={**HEADERS, "Origin": "https://other.test"})
    assert response.status_code == 403


@pytest.mark.parametrize("body", [{}, None, {"concept": ""}, {"concept": None}])
def test_generation_requires_concept_in_request(body):
    with TestClient(app) as client:
        response = client.post("/api/coursework/generate", json=body, headers=HEADERS)
    assert response.status_code == 422


@pytest.mark.parametrize(("rows", "expected"), [
    ([[("리스트",)]], ["리스트"]),
    ([[], [("list", "리스트"), ("loop", "반복")]], ["리스트", "반복"]),
])
def test_authenticated_concept_picker_uses_saved_titles_or_catalog(monkeypatch, rows, expected):
    cursor = MagicMock()
    cursor.fetchone.return_value = None
    cursor.fetchall.side_effect = rows
    monkeypatch.setattr(coursework, "transaction", lambda: nullcontext(cursor))
    monkeypatch.setattr(coursework, "current_learner", lambda *args: SimpleNamespace(id=31))
    with TestClient(app, cookies={"codekkang_session": "x" * 43}) as client:
        response = client.get("/api/coursework/concepts")
    assert response.status_code == 200
    assert response.json() == {"concepts": expected}


def test_saved_focus_concepts_are_account_scoped_and_available_for_practice(monkeypatch):
    cursor = MagicMock()
    rows = {}
    pending = None

    def execute(sql, params):
        nonlocal pending
        if "INSERT INTO learner_focus_concepts" in sql:
            rows[params[0]] = params[1]
        elif "UPDATE learner_focus_concepts" in sql:
            assert params[1] in rows
            rows[params[1]] = params[0]
        elif "SELECT concepts FROM learner_focus_concepts" in sql:
            pending = rows.get(params[0])

    cursor.execute.side_effect = execute
    cursor.fetchone.side_effect = lambda: (pending,) if pending is not None else None
    cursor.fetchall.return_value = [("스택",)]
    learner = SimpleNamespace(id=31)
    monkeypatch.setattr(coursework, "transaction", lambda: nullcontext(cursor))
    monkeypatch.setattr(coursework, "current_learner", lambda *args, **kwargs: learner)
    path = "/api/coursework/focus-concepts"
    with TestClient(app, cookies={"codekkang_session": "x" * 43}) as client:
        def focus_fields(response):
            body = response.json()
            assert "딕셔너리" in body.pop("basic_concepts")
            return body

        assert focus_fields(client.get(path)) == {"learner_id": 31, "initialized": False, "concepts": []}
        saved = client.put(path, json={"learner_id": 31, "concepts": [" 딕셔너리 ", "스택"]},
                           headers=HEADERS)
        assert saved.status_code == 200
        assert focus_fields(saved) == {"learner_id": 31, "initialized": True, "concepts": ["딕셔너리", "스택"]}
        assert client.get("/api/coursework/concepts").json() == {"concepts": ["딕셔너리", "스택"]}
        assert client.get(path).json() == saved.json()

        learner.id = 32
        assert focus_fields(client.get(path)) == {"learner_id": 32, "initialized": False, "concepts": []}
        assert client.put(path, json={"learner_id": 31, "concepts": []}, headers=HEADERS).status_code == 409

        learner.id = 31
        assert client.put(path, json={"learner_id": 31, "concepts": []}, headers=HEADERS).status_code == 200
        assert focus_fields(client.get(path)) == {"learner_id": 31, "initialized": True, "concepts": []}


@pytest.mark.parametrize("concepts", [
    ["반복문"] * 2, ["조건문", "함수", "리스트", "정렬"], [" 자동 입력 "], [""], [2],
])
def test_saved_focus_rejects_unavailable_or_invalid_choices(monkeypatch, concepts):
    cursor = MagicMock()
    cursor.fetchone.return_value = None
    cursor.fetchall.return_value = [("스택",)]
    monkeypatch.setattr(coursework, "transaction", lambda: nullcontext(cursor))
    monkeypatch.setattr(coursework, "current_learner", lambda *args, **kwargs: SimpleNamespace(id=31))
    with TestClient(app, cookies={"codekkang_session": "x" * 43}) as client:
        result = client.put("/api/coursework/focus-concepts",
                            json={"learner_id": 31, "concepts": concepts}, headers=HEADERS)
    assert result.status_code == 422
    assert not any("INSERT" in call.args[0] for call in cursor.execute.call_args_list)


def test_saved_focus_allows_a_new_exercise_after_grading(monkeypatch):
    cursor = MagicMock()
    cursor.fetchone.return_value = (json.dumps(["딕셔너리"]),)
    cursor.fetchall.return_value = [("스택",)]
    monkeypatch.setattr(coursework, "transaction", lambda: nullcontext(cursor))
    monkeypatch.setattr(coursework, "current_learner", lambda *args, **kwargs: SimpleNamespace(id=31))
    monkeypatch.setattr(coursework, "_read", lambda *args, **kwargs:
                        coursework.StoredAssignment(str(uuid4()), {"problem": {"concept": "스택"}},
                                                    False, "", False, {"score": 80}))
    monkeypatch.setattr(coursework, "_legacy_history", lambda *args: (["스택"], []))
    current, (learner, _, context) = coursework._reserve_generation("session", "lease", "딕셔너리")
    assert current is None and learner == 31
    assert context["concept"] == "딕셔너리" and context["concept_list"] == ["딕셔너리", "스택"]


def test_generation_sends_explicit_concept_and_only_known_review_names():
    cursor = MagicMock()
    cursor.fetchall.side_effect = [
        [("반복",), ("리스트",)],
        [('[{"concept":"리스트","line":4,"reason":"private text"},{"concept":"외부"}]',),
         ('[{"concept":"리스트"}]',)],
    ]
    assert coursework._generation_context(cursor, 1, "리스트", ["반복", "리스트"]) == {
        "concept": "리스트",
        "concept_list": ["반복", "리스트"], "recent_practiced_concepts": ["반복", "리스트"],
        "recent_wrong_concepts": ["리스트"],
    }


@pytest.mark.parametrize(("requested", "status"), [
    ("리스트", 200), ("auto", 200), ("반복", 409), ("외부", 422),
])
def test_resuming_unfinished_assignment_checks_vocabulary_and_resolved_concept(monkeypatch, requested, status):
    key = str(uuid4())
    snapshot = {"problem": {"concept": "리스트", "title": "항목 수", "story": "개수를 셉니다.",
                            "intent": "길이", "signature": "def count(items):"},
                "starter_code": "def count(items):\n    pass"}
    cursor = MagicMock()
    cursor.fetchone.return_value = None
    # The enabled catalog no longer contains the concept in the frozen assignment.
    monkeypatch.setenv("CODEGANG_CATALOG_ENABLED", "1")
    cursor.fetchall.return_value = [("반복",)]
    monkeypatch.setattr(coursework, "transaction", lambda: nullcontext(cursor))
    monkeypatch.setattr(coursework, "current_learner", lambda *args, **kwargs: SimpleNamespace(id=31))
    monkeypatch.setattr(coursework, "_read", lambda *args, **kwargs:
                        coursework.StoredAssignment(key, snapshot, False, None, False, None))
    if status != 200:
        with pytest.raises(HTTPException) as exc:
            coursework._reserve_generation("session", "lease", requested)
        assert exc.value.status_code == status
    else:
        restored, work = coursework._reserve_generation("session", "lease", requested)
        assert work is None and str(restored.assignment.id) == key
        assert restored.assignment.concept == "리스트"


def test_errors_logged_as_stage_and_reason_only(caplog):
    with caplog.at_level("WARNING"):
        coursework._log_failure(coursework.coursework_ai.CourseworkError("rubric: http_404"))
        coursework._log_failure(coursework.coursework_ai.CourseworkError("payload: private data"))
    assert "rubric" in caplog.text and "http_404" in caplog.text
    assert "payload" not in caplog.text and "private data" not in caplog.text
