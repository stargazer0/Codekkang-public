import asyncio
import json

import httpx
import pytest


ENDPOINT = "https://department.test/ai"
KEY = "fixture-only"
META = {"model": "test-model", "elapsed_sec": 1.2, "cold_start": False, "retried": 0}
CRITERIA = [{"item": "합계 계산", "points": 70}, {"item": "빈 목록", "points": 30}]


def response(step, payload):
    return httpx.Response(200, json={
        "request_id": payload["request_id"], "step": step, "ok": True,
        "result": {
            "rubric": {"criteria": CRITERIA},
            "grade": {
                "verdict": "정답", "score": 100, "feedback": "통과", "fixed_code": "",
                "items": [{"item": rule["item"], "earned": rule["points"], "max": rule["points"],
                           "reason": "충족"} for rule in CRITERIA],
                "errors": [], "improvements": [], "concepts_to_review": [],
            },
            "generate": {
                "concept": "함수", "title": "합계", "story": "합계를 구합니다.", "intent": "함수",
                "signature": "def total(values):", "solution": "def total(values):\n    return sum(values)",
                "blank_line": 2, "tests": ["assert total([])==0", "assert total([1])==1", "assert total([1,2])==3"],
                "concepts": ["함수"],
            },
            "topic": {
                "concept": "리스트", "title": "간식 목록", "description": "간식을 추가합니다.", "intent": "리스트",
                "requirements": [{"id": 1, "feature": "간식 추가"}], "examples": [{"input": "사과", "output": "사과"}],
                "constraints": ["리스트 사용"], "concepts": ["리스트"], "hints": ["append를 찾아보세요."],
            },
        }[step],
        "meta": META,
    })


@pytest.mark.parametrize("selection", ["auto", "반복문"])
def test_all_documented_operations_use_team_protocol(selection):
    from backend.app.integrations.coursework_ai import CONCEPTS, CourseworkClient, verify_coursework

    steps = []

    def handler(request):
        assert request.url == ENDPOINT and request.headers["X-API-Key"] == KEY
        assert "Authorization" not in request.headers
        payload = json.loads(request.content)
        step = payload["step"]
        steps.append(step)
        if step == "grade":
            assert "concept" not in payload
            assert payload["criteria"] == CRITERIA
            assert payload["run_result"] == {"type": "tests", "passed": 3, "total": 3, "failures": []}
            assert "answer" not in payload and "solution" not in payload
        if step in ("generate", "topic"):
            assert payload["concept"] == selection and payload["concept_list"] == CONCEPTS
            assert payload["recent_wrong_concepts"] == [] and payload["recent_practiced_concepts"] == []
            if selection != "auto":
                envelope = json.loads(response(step, payload).content)
                envelope["result"]["concept"] = selection
                return httpx.Response(200, json=envelope)
        return response(step, payload)

    client = CourseworkClient(ENDPOINT, KEY, transport=httpx.MockTransport(handler))
    result = asyncio.run(verify_coursework(client, concept=selection))
    assert steps == ["rubric", "grade", "generate", "topic"]
    assert result["grade"]["score"] == 100


@pytest.mark.parametrize("failure,error", [
    ("redirect", "http_307"), ("wrong_id", "invalid_response"), ("wrong_step", "invalid_response"),
    ("wrong_total", "invalid_response"), ("duplicate_item", "invalid_response"),
    ("bool_score", "invalid_response"), ("unauthorized", "unauthorized"), ("timeout", "timeout"),
    ("gpu_busy", "gpu_busy"), ("oversized", "invalid_response"), ("fake", "fake_provider"), ("404", "http_404"),
])
def test_bad_surrounding_protocol_never_returns_a_grade(failure, error):
    from backend.app.integrations.coursework_ai import CourseworkClient, CourseworkError, verify_coursework

    calls = []

    def handler(request):
        payload = json.loads(request.content)
        step = payload["step"]
        calls.append(step)
        if step != "grade":
            return response(step, payload)
        if failure == "redirect":
            return httpx.Response(307, headers={"Location": "https://unknown.invalid/ai"})
        if failure == "404":
            return httpx.Response(404, content="Endpoint does not exist")
        if failure == "unauthorized":
            return httpx.Response(401, content=KEY)
        if failure == "timeout":
            raise httpx.ReadTimeout(KEY, request=request)
        if failure == "gpu_busy":
            return httpx.Response(503, json={"request_id": payload["request_id"], "step": step, "ok": False,
                                            "error": "gpu_busy", "detail": KEY})
        if failure == "oversized":
            return httpx.Response(200, content=b"x" * 262145)
        valid = json.loads(response(step, payload).content)
        if failure == "wrong_id":
            valid["request_id"] = "other"
        elif failure == "wrong_step":
            valid["step"] = "rubric"
        elif failure == "wrong_total":
            valid["result"]["score"] = 40
        elif failure == "duplicate_item":
            valid["result"]["items"][1] = valid["result"]["items"][0]
        elif failure == "bool_score":
            valid["result"]["items"][0]["earned"] = True
        elif failure == "fake":
            valid["meta"]["fake"] = True
        return httpx.Response(200, json=valid)

    client = CourseworkClient(ENDPOINT, KEY, transport=httpx.MockTransport(handler))
    with pytest.raises(CourseworkError, match=f"grade: {error}") as exc:
        asyncio.run(verify_coursework(client))
    assert KEY not in str(exc.value)
    assert calls == ["rubric", "grade"]


def test_public_plain_http_requires_an_explicit_transport_choice():
    from backend.app.integrations.coursework_ai import CourseworkClient

    with pytest.raises(ValueError, match="HTTPS"):
        CourseworkClient("http://department.test:18080/ai", KEY)
    CourseworkClient("http://127.0.0.1:18080/ai", KEY)


@pytest.mark.parametrize("endpoint, enabled, accepted", [
    ("http://campus.example.invalid:18080/ai", "true", True),
    ("http://campus.example.invalid:18080/ai", "false", False),
    ("http://campus.example.invalid:18081/ai", "true", False),
    ("http://department.test:18080/ai", "true", False),
    ("https://department.test/ai", "false", True),
])
def test_campus_http_opt_in_only_applies_to_the_approved_endpoint(monkeypatch, endpoint, enabled, accepted):
    from backend.app.integrations.coursework_ai import CourseworkError, configured_client

    monkeypatch.setenv("COURSEWORK_AI_ENDPOINT", endpoint)
    monkeypatch.setenv("COURSEWORK_AI_API_KEY", KEY)
    monkeypatch.setenv("COURSEWORK_AI_ALLOW_CAMPUS_HTTP", enabled)
    monkeypatch.delenv("COURSEWORK_AI_PRIVATE_HTTP", raising=False)
    monkeypatch.delenv("COURSEWORK_AI_UDS", raising=False)
    if accepted:
        client = configured_client()
        assert client.endpoint == endpoint and client.uds is None
    else:
        with pytest.raises(CourseworkError, match="unconfigured"):
            configured_client()


def test_real_coursework_validates_generation_and_grades_learner_evidence(monkeypatch):
    from backend.app.integrations import coursework_ai as ai

    calls = []

    def handler(request):
        payload = json.loads(request.content)
        step = payload["step"]
        calls.append(payload)
        envelope = json.loads(response(step, payload).content)
        if step == "generate":
            # One real failing assertion is discarded before the task is issued.
            envelope["result"]["tests"].insert(0, "assert total([]) == 1")
        if step == "grade":
            assert "answer" not in payload and "solution" not in payload
            assert set(payload["problem"]) == {"story", "signature", "intent"}
            envelope["result"]["fixed_code"] = "def total(values):\n    return 1"
            envelope["result"]["concepts_to_review"] = [{"concept": "없는 개념", "line": 2, "reason": "오류"}]
        return httpx.Response(200, json=envelope)

    monkeypatch.setattr(ai, "configured_client", lambda: ai.CourseworkClient(
        ENDPOINT, KEY, transport=httpx.MockTransport(handler)))
    task = asyncio.run(ai.generate_coursework(concept="함수", concept_list=["함수", "반복"],
                                              recent_wrong_concepts=["반복"], recent_practiced_concepts=["함수"]))
    assert calls[0]["concept"] == task["problem"]["concept"] == "함수"
    assert calls[0]["concept_list"] == ["함수", "반복"]
    assert calls[0]["recent_wrong_concepts"] == ["반복"] and calls[0]["recent_practiced_concepts"] == ["함수"]
    assert len(task["tests"]) == 3
    assert "sum(" not in task["starter_code"] and "solution" not in task["problem"]
    code = "def total(values):\n    return 0"
    marked = asyncio.run(ai.grade_coursework(task, code))
    assert [call["step"] for call in calls] == ["generate", "rubric", "grade"]
    assert task["metadata"]["generate"]["request_id"] == calls[0]["request_id"]
    assert marked["metadata"]["request_id"] == calls[-1]["request_id"]
    assert calls[-1]["submission"] == code
    evidence = calls[-1]["run_result"]
    assert evidence["passed"] == 1 and evidence["total"] == 3 and len(evidence["failures"]) == 2
    assert marked["verdict"] == "오류" and not marked["fixed_code"] and not marked["concepts_to_review"]


def test_local_evidence_is_saved_before_an_unavailable_grade_service(monkeypatch):
    from backend.app.integrations import coursework_ai as ai

    saved = []
    test = "assert total_minutes([1, 2]) == 3"
    snapshot = {"level": "중급", "form": "function", "problem": ai.PROBLEM,
                "concept_list": ["함수"], "rubric": {"criteria": CRITERIA}, "tests": [test]}

    def unavailable(request):
        assert saved == [{"type": "tests", "total": 1, "passed": 0,
                          "failures": [{"test": test, "error": "AssertionError"}]}]
        assert json.loads(request.content)["run_result"] == saved[0]
        raise httpx.ReadTimeout("unavailable", request=request)

    monkeypatch.setattr(ai, "configured_client", lambda: ai.CourseworkClient(
        ENDPOINT, KEY, transport=httpx.MockTransport(unavailable)))
    with pytest.raises(ai.CourseworkError, match="grade: timeout"):
        asyncio.run(ai.grade_coursework(snapshot, "def total_minutes(minutes): return 0", save_evidence=saved.append))


@pytest.mark.parametrize("field", ["title", "concept", "story", "intent", "signature"])
def test_live_generation_repairs_a_problem_that_exceeds_its_v12_column(monkeypatch, field):
    from backend.app.integrations import coursework_ai as ai

    long_concept = "가" * 201
    steps = []

    def handler(request):
        payload = json.loads(request.content)
        step = payload["step"]
        steps.append(step)
        envelope = response(step, payload).json()
        if len(steps) == 1:
            problem = envelope["result"]
            if field == "signature":
                for name in ("signature", "solution"):
                    problem[name] = problem[name].replace("values", "p" * 301)
            else:
                problem[field] = {"title": "가" * 151, "concept": long_concept,
                                  "story": "가" * 21846, "intent": "가" * 301}[field]
        return httpx.Response(200, json=envelope)

    monkeypatch.setenv("CODEGANG_COURSEWORK_ENABLED", "1")
    monkeypatch.setattr(ai, "configured_client", lambda: ai.CourseworkClient(
        ENDPOINT, KEY, transport=httpx.MockTransport(handler)))
    saved = asyncio.run(ai.generate_coursework(concept="auto", concept_list=["함수", long_concept]))
    assert steps == ["generate", "generate", "rubric"]
    assert saved["problem"]["title"] == "합계"


def test_live_grading_replays_a_list_rubric_and_repairs_oversized_feedback(monkeypatch):
    from backend.app.integrations import coursework_ai as ai

    requests = []
    snapshot = {"level": "중급", "form": "function", "problem": ai.PROBLEM, "solution": ai.REFERENCE_CODE,
                "concept_list": ["함수"], "rubric": CRITERIA, "tests": ["assert total_minutes([1, 2]) == 3"]}

    def handler(request):
        payload = json.loads(request.content)
        requests.append(payload)
        assert payload["criteria"] == CRITERIA
        envelope = response("grade", payload).json()
        if len(requests) == 1:
            envelope["result"]["feedback"] = "가" * 21846
        return httpx.Response(200, json=envelope)

    monkeypatch.setenv("CODEGANG_COURSEWORK_ENABLED", "1")
    monkeypatch.setattr(ai, "configured_client", lambda: ai.CourseworkClient(
        ENDPOINT, KEY, transport=httpx.MockTransport(handler)))
    marked = asyncio.run(ai.grade_coursework(snapshot, ai.REFERENCE_CODE))
    assert len(requests) == 2 and marked["feedback"] == "통과"
    assert marked["run_result"]["passed"] == 1


def test_unsafe_and_oversized_submissions_are_never_sent_for_grading():
    from backend.app.integrations.coursework_runner import UnsupportedProgram, run_tests

    tests = ["assert total([3, 4]) == 7", "assert total([]) == 0"]
    for line in ["return open('test')", "return 'a' * (2 ** 100)", "return [0] * 1000000",
                 "while True:\n        pass"]:
        with pytest.raises(UnsupportedProgram):
            run_tests("def total(values):\n    " + line, tests)
    loop = "def total(values):\n    result = 0\n    for n in values:\n        result += n\n    return result"
    assert run_tests(loop, tests) == {"type": "tests", "passed": 2, "total": 2, "failures": []}


@pytest.fixture
def grade_wrong_answer(monkeypatch):
    from backend.app.integrations import coursework_ai as ai

    def run(handler):
        monkeypatch.setattr(ai, "configured_client", lambda: ai.CourseworkClient(
            ENDPOINT, KEY, transport=httpx.MockTransport(handler)))
        snapshot = {"level": "중급", "form": "function", "problem": dict(ai.PROBLEM), "rubric": {"criteria": CRITERIA},
                    "concept_list": ["함수"], "tests": ["assert total_minutes([1, 2]) == 3"], "solution": ai.REFERENCE_CODE}
        result = asyncio.run(ai.grade_coursework(snapshot, "def total_minutes(minutes):\n    return 0"))
        assert snapshot["problem"] == ai.PROBLEM
        return result

    return run


@pytest.mark.parametrize("failure,field", [
    ("total", "score"), ("label", "items[0].item"), ("max", "items[0].max"), ("earned", "items[0].earned"),
    ("reason", "items[0].reason"), ("verdict", "verdict"), ("feedback", "feedback"), ("empty_feedback", "feedback"),
    ("missing_items", "items"), ("invalid_json", "JSON"), ("bad_json", "JSON"),
    ("bad_result_unicode", "UTF-8"), ("nonfinite_result", "JSON"),
])
def test_grading_repairs_only_the_response_for_same_wrong_answer(grade_wrong_answer, failure, field):
    calls = []

    def handler(request):
        payload = json.loads(request.content)
        calls.append(payload)
        envelope = response("grade", payload).json()
        result = envelope["result"]
        result.update(score=10, verdict="오류", feedback="입력 목록을 실제로 합산하세요.")
        result["items"][0]["earned"], result["items"][1]["earned"] = 0, 10
        if len(calls) == 1:
            if failure == "total":
                result["score"] = 99
            elif failure == "label":
                result["items"][0]["item"] = "PRIVATE-RAW-MODEL-TEXT"
            elif failure == "max":
                result["items"][0]["max"] = 71
            elif failure == "earned":
                result["items"][0]["earned"] = True
            elif failure == "reason":
                result["items"][0]["reason"] = None
            elif failure == "verdict":
                result["verdict"] = "오답"
            elif failure == "feedback":
                result["feedback"] = None
            elif failure == "empty_feedback":
                result["feedback"] = "  "
            elif failure == "missing_items":
                result["items"] = []
            elif failure == "bad_json":
                return httpx.Response(200, content=b"not-json")
            elif failure == "invalid_json":
                envelope.update(ok=False, error="invalid_json", detail="PRIVATE-RAW-MODEL-TEXT")
                return httpx.Response(502, json=envelope)
            elif failure in ("nonfinite_result", "bad_result_unicode"):
                result["errors"] = [float("nan") if failure == "nonfinite_result" else chr(0xD800)]
                return httpx.Response(200, content=json.dumps(envelope, ensure_ascii=True).encode("ascii"))
        return httpx.Response(200, json=envelope)

    grade = grade_wrong_answer(handler)
    first, repair = calls
    assert first["request_id"] != repair["request_id"] and repair["step"] == first["step"] == "grade"
    assert first["problem"]["intent"] and repair["problem"]["intent"].startswith(first["problem"]["intent"])
    feedback = repair["problem"]["intent"][len(first["problem"]["intent"]):]
    assert field in feedback and "PRIVATE-RAW-MODEL-TEXT" not in feedback
    if failure == "total":
        assert "score=99" in feedback and "earned 합계=10" in feedback
        # One failed assertion determines the verdict; partial credit still uses the rubric.
        assert "오류" in first["problem"]["intent"]
    for key in ("criteria", "submission", "run_result", "concept_list"):
        assert repair[key] == first[key]
    assert first["criteria"] == CRITERIA and "solution" not in repair and "answer" not in repair
    assert grade["score"] == 10 and grade["verdict"] == "오류" and grade["run_result"]["passed"] == 0
    assert grade["metadata"]["grade_attempts"] == 2 and grade["metadata"]["request_id"] == repair["request_id"]
    assert field in grade["metadata"]["repair_feedback"] and "PRIVATE-RAW-MODEL-TEXT" not in grade["metadata"]["repair_feedback"]


@pytest.mark.parametrize("failure,expected_calls", [
    ("invalid_items", 2), ("unauthorized", 1), ("network", 1), ("fake", 1), ("wrong_request_id", 1),
    ("bad_meta_unicode", 1), ("fake_invalid_json", 1),
])
def test_invalid_grades_never_become_scores(grade_wrong_answer, failure, expected_calls):
    from backend.app.integrations.coursework_ai import CourseworkError

    calls = []

    def handler(request):
        payload = json.loads(request.content)
        calls.append(payload)
        if failure == "unauthorized":
            return httpx.Response(401)
        if failure == "network":
            raise httpx.ConnectError("offline", request=request)
        envelope = response("grade", payload).json()
        if failure == "invalid_items":
            envelope["result"]["items"] = []
        elif failure == "fake":
            envelope["meta"]["fake"] = True
        elif failure == "fake_invalid_json":
            envelope.update(ok=False, error="invalid_json")
            envelope["meta"]["fake"] = True
        elif failure == "bad_meta_unicode":
            envelope["meta"]["model"] = chr(0xD800)
            return httpx.Response(200, content=json.dumps(envelope, ensure_ascii=True).encode("ascii"))
        else:
            envelope["request_id"] = "not-this-request"
        return httpx.Response(200, json=envelope)

    with pytest.raises(CourseworkError):
        grade_wrong_answer(handler)
    assert len(calls) == expected_calls


@pytest.mark.parametrize("untrusted_score", ["PRIVATE-MODEL-OUTPUT", 10**100, True])
def test_sum_repair_only_quotes_bounded_integer_points(untrusted_score):
    from backend.app.integrations.coursework_ai import RejectedGrade, _grade

    result = response("grade", {"request_id": "fixture"}).json()["result"]
    result["items"][0]["earned"], result["items"][1]["earned"] = 3, 16
    result["score"] = untrusted_score
    with pytest.raises(RejectedGrade) as error:
        _grade(result, {r["item"]: r["points"] for r in CRITERIA})
    assert "earned 합계=19" in error.value.feedback
    assert str(untrusted_score) not in error.value.feedback


def test_runner_resets_mutable_inputs_and_accounts_for_runtime_and_syntax_errors():
    from backend.app.integrations.coursework_runner import UnsupportedProgram, run_tests

    code = "def first(values):\n    return values[0]"
    tests = ["assert first([3, 4]) == 3", "assert first([]) == 0"]
    assert run_tests(code, tests)["failures"] == [{"test": tests[1], "error": "IndexError"}]
    assert run_tests("def first(:", tests)["failures"] == [
        {"test": test, "error": "SyntaxError"} for test in tests]
    append = "def first(values):\n    alias = values\n    alias += [1]\n    return len(values)"
    source = "assert first([]) == 1"
    assert run_tests(append, [source, source])["passed"] == 2
    with pytest.raises(UnsupportedProgram):
        run_tests("def first(values):\n    for a in range(200):\n        for b in range(200):\n            pass", tests)


def test_coursework_uds_configuration(monkeypatch):
    from backend.app.integrations import coursework_ai as ai

    paths = []
    def transport(*, uds):
        paths.append(uds)
        def respond(req):
            payload = json.loads(req.content)
            return response(payload["step"], payload)
        return httpx.MockTransport(respond)
    monkeypatch.setattr(httpx, "AsyncHTTPTransport", transport)
    monkeypatch.setenv("COURSEWORK_AI_ENDPOINT", "http://127.0.0.1/ai")
    monkeypatch.setenv("COURSEWORK_AI_API_KEY", KEY)
    monkeypatch.setenv("COURSEWORK_AI_UDS", "/run/coursework/ai.sock")
    asyncio.run(ai.generate_coursework(concept="auto", concept_list=["함수"]))
    assert paths == ["/run/coursework/ai.sock", "/run/coursework/ai.sock"]


def test_invalid_generation_retries_then_stops_before_rubric(monkeypatch):
    from backend.app.integrations import coursework_ai as ai

    calls = []
    def handler(request):
        payload = json.loads(request.content)
        calls.append(payload["step"])
        envelope = json.loads(response("generate", payload).content)
        envelope["result"]["tests"] = ["assert total([]) == 0"] * 3
        return httpx.Response(200, json=envelope)

    monkeypatch.setattr(ai, "configured_client", lambda: ai.CourseworkClient(
        ENDPOINT, KEY, transport=httpx.MockTransport(handler)))
    with pytest.raises(ai.CourseworkError, match="generate: unusable_tests"):
        asyncio.run(ai.generate_coursework(concept="함수", concept_list=["함수"]))
    assert calls == ["generate", "generate"]


@pytest.mark.parametrize("first_result,repair_term", [
    ({"solution": "def total(values):\n    return round(sum(values))"}, "round"),
    ({"blank_line": 1}, "blank_line"),
    ({"tests": ["assert total([]) == 0"] * 3}, "distinct"),
    ({"tests": ["assert total([])==12", "assert total([1])==12", "assert total([2])==12"]}, "expected"),
])
def test_learner_generation_sends_runner_rules_then_specific_repair(monkeypatch, first_result, repair_term):
    from backend.app.integrations import coursework_ai as ai
    from backend.app.integrations.coursework_runner import run_tests

    calls = []

    def handler(request):
        payload = json.loads(request.content)
        calls.append(payload)
        envelope = response(payload["step"], payload).json()
        if len(calls) == 1:
            envelope["result"].update(first_result)
        return httpx.Response(200, json=envelope)

    monkeypatch.setattr(ai, "configured_client", lambda: ai.CourseworkClient(
        ENDPOINT, KEY, transport=httpx.MockTransport(handler)))
    assignment = asyncio.run(ai.generate_coursework(concept="함수", concept_list=["함수", "변수"],
                                                    interest="음악", recent_wrong_concepts=["변수"]))
    first, retry, rubric = calls
    assert [c["step"] for c in calls] == ["generate", "generate", "rubric"]
    assert first["request_id"] != retry["request_id"]
    assert retry["concept"] == first["concept"] == "함수"
    assert retry["recent_wrong_concepts"] == first["recent_wrong_concepts"] == ["변수"]
    # The department template forwards interest and ignores unknown request fields.
    assert "assert " in first["interest"] and "음악" in first["interest"]
    assert retry["interest"].startswith(first["interest"])
    repair = retry["interest"][len(first["interest"]):]
    assert repair_term in repair
    assert "break" in first["interest"] and "continue" in first["interest"]
    example = repair.split("```python\n", 1)[1].split("\n```", 1)[0]
    assert run_tests(example, ["assert count_positive([-1, 0, 2, 9]) == 2"])["passed"] == 1
    assert "interest" not in rubric and assignment["metadata"]["generate"]["runner_attempts"] == 2
    assert rubric["answer"] == "def total(values):\n    return sum(values)"
    assert assignment["tests"] == ["assert total([])==0", "assert total([1])==1", "assert total([1,2])==3"]


@pytest.mark.parametrize("invalid", [chr(0xD800), float("nan"), float("inf")])
def test_generate_rejects_payload_that_cannot_be_stored_as_utf8_json(invalid):
    from backend.app.integrations.coursework_ai import CourseworkClient, CourseworkError

    def handler(request):
        payload = json.loads(request.content)
        envelope = json.loads(response("generate", payload).content)
        envelope["result"]["story"] = invalid
        return httpx.Response(200, content=json.dumps(envelope, ensure_ascii=True).encode("ascii"))

    client = CourseworkClient(ENDPOINT, KEY, transport=httpx.MockTransport(handler))
    with pytest.raises(CourseworkError, match="generate: invalid_response"):
        asyncio.run(client.request("generate", {"concept": "auto", "concept_list": ["함수"],
                                                "recent_wrong_concepts": [], "recent_practiced_concepts": []}))


@pytest.mark.parametrize("step", ["generate", "topic"])
@pytest.mark.parametrize(("selection", "returned", "count"),
                         [("auto", "미등록", 2), ("함수", "리스트", 1), ("함수", None, 1)])
def test_concept_result_retry_policy_for_each_generation_step(step, selection, returned, count):
    from backend.app.integrations import coursework_ai as ai

    calls = []
    def handler(request):
        payload = json.loads(request.content)
        operation = payload["step"]
        calls.append(operation)
        envelope = json.loads(response(operation, payload).content)
        if operation in ("generate", "topic") and selection != "auto":
            envelope["result"]["concept"] = selection
        if operation == step:
            envelope["result"]["concept"] = returned
        return httpx.Response(200, json=envelope)

    client = ai.CourseworkClient(ENDPOINT, KEY, transport=httpx.MockTransport(handler))
    with pytest.raises(ai.CourseworkError, match=step + ": "):
        asyncio.run(ai.verify_coursework(client, concept=selection))
    assert calls.count(step) == count


@pytest.mark.parametrize("step", ["generate", "topic"])
@pytest.mark.parametrize("choice", [{}, {"concept": "Auto"}, {"concept": " 함수"}])
def test_missing_and_unlisted_wire_selections_are_rejected_before_http(step, choice):
    from backend.app.integrations import coursework_ai as ai

    client = ai.CourseworkClient(ENDPOINT, KEY, transport=httpx.MockTransport(
        lambda req: pytest.fail("invalid selection reached upstream")))
    with pytest.raises(ai.CourseworkError, match=step + ": bad_request"):
        asyncio.run(client.request(step, {**choice, "concept_list": ["함수"],
                                          "recent_wrong_concepts": [], "recent_practiced_concepts": []}))


@pytest.mark.parametrize("selection", ["auto", "함수"])
def test_learner_rubric_waits_for_an_acceptable_final_concept(monkeypatch, selection):
    from backend.app.integrations import coursework_ai as ai

    calls = []
    def handler(request):
        payload = json.loads(request.content)
        step = payload["step"]
        calls.append(step)
        envelope = json.loads(response(step, payload).content)
        if len(calls) == 1:
            envelope["result"]["concept"] = "없는 개념"
        return httpx.Response(200, json=envelope)

    monkeypatch.setattr(ai, "configured_client", lambda: ai.CourseworkClient(
        ENDPOINT, KEY, transport=httpx.MockTransport(handler)))
    work = ai.generate_coursework(concept=selection, concept_list=["함수", "리스트"])
    snapshot = asyncio.run(work)
    assert snapshot["problem"]["concept"] == "함수"
    assert calls == ["generate", "generate", "rubric"]
