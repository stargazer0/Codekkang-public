from uuid import uuid4
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

from backend.app.main import app


HEADERS = {"X-Codekkang-Request": "1", "Content-Type": "application/json"}
SUBMIT = f"/api/coursework/{uuid4()}/submit"


@pytest.mark.parametrize(("method", "path", "body"), [
    ("GET", "/api/coursework/current", None),
    ("POST", "/api/coursework/generate", {}),
    ("POST", "/api/coursework/generate", None),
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


def test_generation_uses_personal_vocabulary_and_sends_only_known_review_names():
    from backend.app.api import coursework

    cursor = MagicMock()
    cursor.fetchall.side_effect = [
        [("반복",), ("리스트",)],
        [("반복",), ("리스트",)],
        [('[{"concept":"리스트","line":4,"reason":"private text"},{"concept":"외부"}]',),
         ('[{"concept":"리스트"}]',)],
    ]
    assert coursework._generation_context(cursor, 1) == {
        "concept_list": ["반복", "리스트"], "recent_practiced_concepts": ["반복", "리스트"],
        "recent_wrong_concepts": ["리스트"],
    }


def test_errors_logged_as_stage_and_reason_only(caplog):
    from backend.app.api import coursework

    with caplog.at_level("WARNING"):
        coursework._log_failure(coursework.coursework_ai.CourseworkError("rubric: http_404"))
        coursework._log_failure(coursework.coursework_ai.CourseworkError("payload: private data"))
    assert "rubric" in caplog.text and "http_404" in caplog.text
    assert "payload" not in caplog.text and "private data" not in caplog.text
