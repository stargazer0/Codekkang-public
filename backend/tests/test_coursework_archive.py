from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from backend.app.api import coursework
from backend.app.main import app


@pytest.mark.parametrize("answer,expected", [("print(1)", 200), ("print(2)", 409)])
def test_rehearsal_reads_frozen_grade_without_a_new_scoring_job(monkeypatch, answer, expected):
    key = str(uuid4())
    cursor = MagicMock()
    stored = (
        key, "반복", "반복 횟수", "개수를 셉니다", "반복", "def count(x):", "def count(x): pass",
        "print(1)", "GRADED", 67, "WRONG", "한 입력에서 결과가 다릅니다",
        '{"generation":{"hints":["값이 변하는 순간을 찾아보세요."]}}',
    )
    cursor.fetchone.side_effect = [stored, None]
    monkeypatch.setenv("CODEGANG_COURSEWORK_REHEARSAL", "1")
    monkeypatch.setattr(coursework, "transaction", lambda: nullcontext(cursor))
    monkeypatch.setattr(coursework, "current_learner", lambda *args, **kwargs: SimpleNamespace(id=17))
    with TestClient(app, cookies={"codekkang_session": "x" * 43}) as client:
        response = client.post(f"/api/coursework/{key}/submit", json={"code": answer},
                               headers={"X-Codekkang-Request": "1"})
    assert response.status_code == expected
    if expected == 200:
        result = response.json()["assignment"]
        assert result["id"] == key and result["grade"]["score"] == 67
        assert result["grade"]["verdict"] == "오류"
        assert result["hints"] == ["값이 변하는 순간을 찾아보세요."]
        assert response.headers["X-Coursework-Source"] == "codegang-v1.2"


def test_frozen_assignment_restores_a_prior_answer_without_changing_the_last_submission(monkeypatch):
    key = str(uuid4())
    prior = "print(1)"
    cursor = MagicMock()
    last = (key, "합계", "집계", "숫자 집계", "반복", "def count(x):", "def count(x): pass",
            "print(2)", "GRADED", 100, "CORRECT", "통과", None)
    cursor.fetchone.side_effect = [last, (prior, 33, "WRONG", "경계값"), last]
    monkeypatch.setenv("CODEGANG_COURSEWORK_REHEARSAL", "1")
    monkeypatch.setattr(coursework, "transaction", lambda: nullcontext(cursor))
    monkeypatch.setattr(coursework, "current_learner", lambda *args, **kwargs: SimpleNamespace(id=17))
    with TestClient(app, cookies={"codekkang_session": "x" * 43}) as client:
        response = client.post(f"/api/coursework/{key}/submit", json={"code": prior},
                               headers={"X-Codekkang-Request": "1"})
        assert response.status_code == 200
        assert response.json()["assignment"]["grade"]["score"] == 33
        latest = client.get("/api/coursework/current").json()["assignment"]
        assert latest["grade"]["score"] == 100 and latest["submission_code"] == "print(2)"
