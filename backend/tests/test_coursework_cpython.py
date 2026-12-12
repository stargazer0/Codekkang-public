from contextlib import contextmanager
import json
from pathlib import Path
import runpy
from types import SimpleNamespace

from fastapi.testclient import TestClient
import httpx
import pytest

from backend.app.api import coursework
from backend.app.main import app
from backend.tests.coursework_database import cursor
from backend.tests.test_coursework_ai import ENDPOINT, KEY, response as provider_response


REFERENCE = """from collections import Counter

def labels(values):
    counts = Counter(values)
    return {value: f'{count}번' for value, count in counts.items()}"""


def test_new_python_coursework_grades_and_persists_without_changing_legacy(monkeypatch, cursor):
    @contextmanager
    def transaction():
        with cursor.connection:
            yield cursor

    ai = coursework.coursework_ai
    active = False
    busy = False
    broker_calls = []
    provider_calls = []

    def provider(request):
        payload = json.loads(request.content)
        step = payload["step"]
        provider_calls.append(payload)
        body = provider_response(step, payload).json()
        if step == "generate" and active:
            body["result"].update(
                signature="def labels(values):",
                solution=REFERENCE,
                blank_line=4,
                tests=["assert labels([]) == {}", "assert labels(['a']) == {'a': '1번'}",
                       "assert labels(['b', 'b']) == {'b': '2번'}"],
            )
        if step == "grade":
            status, evidence = cursor.execute(
                "SELECT status,test_result FROM codegang.problem_attempts WHERE submitted_answer=%s",
                (payload["submission"],),
            ).fetchone()
            assert not cursor.connection.in_transaction
            assert status == "GRADING"
            assert json.loads(evidence)["passed"] == payload["run_result"]["passed"]
        return httpx.Response(200, json=body)

    def broker(request):
        body = json.loads(request.content)
        broker_calls.append(body)
        assert request.url.path == "/run"
        assert body.keys() == {"code", "function", "cases"}
        assert body["function"] == "labels"
        assert body["cases"] == [["[]"], ["['a']"], ["['b', 'b']"]]
        if busy:
            return httpx.Response(503)
        return httpx.Response(200, json={
            "results": [{"value": "{}"}, {"value": "{'a': '1번'}"}, {"value": "{'b': '2번'}"}],
        })

    monkeypatch.setenv("CODEGANG_COURSEWORK_ENABLED", "1")
    monkeypatch.setenv("COURSEWORK_RUNNER_UDS", "/run/ccleccle-runner/runner.sock")
    monkeypatch.delenv("COURSEWORK_RUNNER_ENABLED", raising=False)
    monkeypatch.setattr(coursework, "transaction", transaction)
    monkeypatch.setattr(coursework, "_lock_owner", lambda *args: SimpleNamespace(id=31))
    monkeypatch.setattr(coursework.study, "record", lambda *args, **kwargs: {})
    monkeypatch.setattr(coursework, "current_learner", lambda *a, **kw: SimpleNamespace(id=31))
    monkeypatch.setattr(coursework, "_concept_titles", lambda *a: ["함수"])
    monkeypatch.setattr(ai, "configured_client", lambda: ai.CourseworkClient(
        ENDPOINT, KEY, transport=httpx.MockTransport(provider)))
    monkeypatch.setattr(httpx, "HTTPTransport", lambda **kwargs: httpx.MockTransport(broker))
    headers = {"X-Codekkang-Request": "1"}
    cookies = {"codekkang_session": "x" * 43}

    with TestClient(app, headers=headers, cookies=cookies) as client:
        legacy = client.post("/api/coursework/generate", json={"concept": "함수"}).json()["assignment"]
        legacy_url = f"/api/coursework/{legacy['id']}/submit"
        assert client.post(legacy_url, json={"code": "def total(values): return sum(values)"}).status_code == 200
        with transaction():
            cursor.execute("UPDATE coursework_assignments SET created_at='2000-01-01'")

        active = True
        monkeypatch.setenv("COURSEWORK_RUNNER_ENABLED", "1")
        generated = client.post("/api/coursework/generate", json={"concept": "함수"})
        assert generated.status_code == 200, generated.text
        published = generated.json()["assignment"]
        assert published["signature"] == "def labels(values):"
        assert "tests" not in published and "solution" not in published
        snapshot = json.loads(cursor.execute(
            "SELECT snapshot_json FROM coursework_assignments WHERE id=%s", (published["id"],),
        ).fetchone()[0])
        assert snapshot["runner_version"] == "cpython-v1"
        assert [call["interest"] for call in provider_calls if call["step"] == "generate"][-1] is None

        submit = f"/api/coursework/{published['id']}/submit"
        busy = True
        before_grade_calls = sum(call["step"] == "grade" for call in provider_calls)
        assert client.post(submit, json={"code": REFERENCE}).status_code == 503
        assert client.get("/api/coursework/current").json()["assignment"]["status"] == "retryable"
        assert sum(call["step"] == "grade" for call in provider_calls) == before_grade_calls

        busy = False
        monkeypatch.setenv("COURSEWORK_RUNNER_ENABLED", "0")
        graded = client.post(submit, json={"code": REFERENCE})
        assert graded.status_code == 200
        assert graded.json()["assignment"]["grade"]["score"] == 100
        assert client.post(submit, json={"code": REFERENCE}).json() == graded.json()
        assert client.get("/api/coursework/current").json() == graded.json()
        assert len(broker_calls) == 3
        result = cursor.execute(
            "SELECT status,score,test_result,grading_detail FROM codegang.problem_attempts WHERE submitted_answer=%s",
            (REFERENCE,),
        ).fetchone()
        assert result[:2] == ("GRADED", 100)
        assert json.loads(result[2])["passed"] == 3
        assert json.loads(result[3])["metadata"]["request_id"]
        assert provider_calls[-1]["run_result"] == {"type": "tests", "passed": 3, "total": 3, "failures": []}

        legacy_again = client.post(legacy_url, json={"code": "def total(values):\n    return sum(values)"})
        assert legacy_again.status_code == 200
        assert legacy_again.json()["assignment"]["grade"]["score"] == 100
        assert len(broker_calls) == 3
        assert cursor.execute("SELECT COUNT(*) FROM codegang.problem_attempts").fetchone() == (3,)


def test_cpython_case_rejects_arguments_outside_the_broker_envelope():
    from backend.app.integrations import coursework_cpython as runner
    from backend.app.integrations.coursework_runner import UnsupportedProgram

    function = "x" * 129
    with pytest.raises(UnsupportedProgram):
        runner.parse_case(f"assert {function}([]) == 0")
    numbers = ",".join(["123456"] * 220)
    with pytest.raises(UnsupportedProgram):
        runner.parse_case(f"assert sample([{numbers}]) == 0")


def test_cpython_distinguishes_dict_input_order_and_return_types():
    from backend.app.integrations import coursework_cpython as runner

    first = runner.parse_case("assert sample({'a':1,'b':2}) == {'letter': (True,)}")
    second = runner.parse_case("assert sample({'b':2,'a':1}) == {'letter': (True,)}")
    assert first.arguments != second.arguments
    assert runner._result_error({"value": "{'letter': (True,)}"}, first.expected) is None
    assert runner._result_error({"value": "{'letter': [True]}"}, first.expected) == "AssertionError"
    assert runner._result_error({"value": "{'letter': (1,)}"}, first.expected) == "AssertionError"


def test_starter_keeps_type_hints_without_requiring_private_imports(monkeypatch):
    ai = coursework.coursework_ai
    exercise = provider_response("generate", {"request_id": "probe"}).json()["result"]
    signature = "def total(values: List[int], offset=0) -> Optional[int]:"
    exercise.update(signature=signature, blank_line=3,
                    solution=f"from typing import List, Optional\n{signature}\n    return sum(values) + offset")
    monkeypatch.setattr(ai.cpython, "run_tests", lambda code, tests: {"failures": []})
    snapshot = ai._prepare_exercise(exercise, ["함수"], use_cpython=True)
    assert snapshot["problem"]["signature"] == "def total(values: 'List[int]', offset=0) -> 'Optional[int]':"
    assert snapshot["starter_code"] == snapshot["problem"]["signature"] + "\n    pass"
    assert snapshot["solution"] == exercise["solution"]


def test_starter_rejects_default_requiring_a_private_binding(monkeypatch):
    ai = coursework.coursework_ai
    exercise = provider_response("generate", {"request_id": "probe"}).json()["result"]
    signature = "def total(values, offset=BASE):"
    exercise.update(signature=signature, blank_line=3,
                    solution=f"BASE = 0\n{signature}\n    return sum(values) + offset")
    monkeypatch.setattr(ai.cpython, "run_tests", lambda code, tests: {"failures": []})
    with pytest.raises(ai.RejectedRunnerSyntax) as rejected:
        ai._prepare_exercise(exercise, ["함수"], use_cpython=True)
    assert "literal parameter defaults" in rejected.value.feedback


def test_deployment_probe_accepts_wrong_answers_but_rejects_broken_or_missing_runs():
    script = Path(__file__).resolve().parents[2] / "infra/deploy/verify-coursework.py"
    verify = runpy.run_path(str(script))["verify_probe"]
    evidence = {"passed": 0, "total": 3, "failures": [{"error": "AssertionError"} for _ in range(3)]}
    verify(evidence, 3)
    with pytest.raises(AssertionError):
        verify(evidence, 4)
    evidence["failures"][0]["error"] = "RuntimeError"
    with pytest.raises(AssertionError):
        verify(evidence, 3)
