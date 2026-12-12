from contextlib import contextmanager
from hashlib import sha256
import json
from types import SimpleNamespace

from fastapi import HTTPException
from fastapi.testclient import TestClient
import httpx
import pytest

from backend.app.api import coursework
from backend.app.main import app
from backend.tests.coursework_database import cursor
from backend.tests.test_coursework_ai import ENDPOINT, KEY, response as provider_response


def test_live_generate_grade_retry_and_replay(monkeypatch, cursor):
    @contextmanager
    def transaction():
        with cursor.connection:
            yield cursor

    partial = "def total(values): return 0"
    correct = "def total(values): return sum(values)"
    calls = []

    def provider(request):
        payload = json.loads(request.content)
        step = payload["step"]
        calls.append(step)
        envelope = provider_response(step, payload).json()
        if step == "generate":
            envelope["result"]["hints"] = ["합계를 보관할 변수를 떠올리세요."]
        if step == "grade":
            row = cursor.execute("""SELECT status, test_result FROM codegang.problem_attempts
                WHERE submitted_answer=%s""", (payload["submission"],)).fetchone()
            assert not cursor.connection.in_transaction
            assert row[0] == "GRADING"
            evidence = json.loads(row[1])
            assert evidence["passed"] == payload["run_result"]["passed"]
            if calls.count("grade") == 1:
                raise httpx.ReadTimeout("unavailable", request=request)
            if payload["submission"] == partial:
                envelope["result"]["score"] = 30
                envelope["result"]["items"][0]["earned"] = 0
        return httpx.Response(200, json=envelope)

    ai = coursework.coursework_ai
    monkeypatch.setenv("CODEGANG_COURSEWORK_ENABLED", "1")
    monkeypatch.setattr(coursework, "transaction", transaction)
    monkeypatch.setattr(coursework, "_lock_owner", lambda *args: SimpleNamespace(id=31))
    monkeypatch.setattr(coursework.study, "record", lambda *args, **kwargs: {})
    monkeypatch.setattr(coursework, "current_learner", lambda *args, **kwargs: SimpleNamespace(id=31))
    monkeypatch.setattr(coursework, "_concept_titles", lambda *args: ["함수"])
    monkeypatch.setattr(ai, "configured_client", lambda: ai.CourseworkClient(
        ENDPOINT, KEY, transport=httpx.MockTransport(provider)))
    with TestClient(app, cookies={"codekkang_session": "x" * 43}, headers={"X-Codekkang-Request": "1"}) as client:
        generate = "/api/coursework/generate"
        generated = client.post(generate, json={"concept": "auto"})
        assert generated.status_code == 200 and generated.headers["X-Coursework-Source"] == "codegang-v1.2"
        assignment = generated.json()["assignment"]
        key = assignment["id"]
        assert assignment["hints"] == ["합계를 보관할 변수를 떠올리세요."]
        assert client.get("/api/coursework/current").json()["assignment"]["hints"] == assignment["hints"]
        assert calls == ["generate", "rubric"]
        assert assignment["status"] == "ready" and "tests" not in assignment
        assert client.post(generate, json={"concept": "함수"}).json() == generated.json()
        submit = f"/api/coursework/{key}/submit"
        failed = client.post(submit, json={"code": partial})
        assert failed.status_code == 503
        assert client.get("/api/coursework/current").json()["assignment"]["status"] == "retryable"
        status, evidence = cursor.execute("SELECT status,test_result FROM codegang.problem_attempts").fetchone()
        assert status == "FAILED" and json.loads(evidence)["passed"] == 1
        retry = client.post(submit, json={"code": partial})
        grade = retry.json()["assignment"]["grade"]
        assert (grade["score"], grade["verdict"], grade["feedback"]) == (30, "오류", "통과")
        assert sum(c["points"] for c in grade["criteria"]) == 30

        # Interrupt the next worker after its claim. Only its exact answer may resume the active lease.
        digest = sha256(correct.encode()).digest()
        coursework._reserve_grade("session", key, correct, digest, "old-worker")
        assert client.post(submit, json={"code": correct}).json()["assignment"]["status"] == "grading"
        assert client.post(submit, json={"code": partial}).status_code == 409
        with transaction():
            cursor.execute("UPDATE coursework_submissions SET lease_until='2000-01-01' WHERE code_hash=%s", (digest,))
        with pytest.raises(HTTPException) as expired:
            coursework._record_evidence(31, key, digest, "old-worker", {"passed": 0, "total": 1, "failures": []})
        assert expired.value.status_code == 409
        complete = client.post(submit, json={"code": correct})
        assert complete.json()["assignment"]["grade"]["score"] == 100

        # Change only the rollback copy to distinguish canonical scores and feedback on an older replay.
        with transaction():
            cursor.execute("UPDATE coursework_submissions SET grade_json='{}' WHERE code=%s", (partial,))
        replay = client.post(submit, json={"code": partial})
        assert replay.headers["X-Coursework-Source"] == "codegang-v1.2" and replay.json() == retry.json()
        current = client.get("/api/coursework/current")
        assert current.headers["X-Coursework-Source"] == "codegang-v1.2" and current.json() == replay.json()
        assert calls == ["generate", "rubric", "grade", "grade", "grade"]
        assert cursor.execute("SELECT COUNT(*) FROM codegang.problem_attempts").fetchone() == (2,)
