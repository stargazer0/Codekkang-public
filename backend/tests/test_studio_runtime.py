"""Exercise the Studio boundary using literal fixtures, never exec in the web process."""

import ast
import asyncio
from collections import Counter
import json

import httpx
import pytest

from backend.app import studio_content as studio
from backend.app.integrations import coursework_cpython as cpython, coursework_runner as legacy
from backend.app.integrations.coursework_ai import RejectedExercise
from backend.tests import studio_python_smoke as smoke
from backend.tests.ai_stub import studio_review_result
from backend.tests.studio_v2_fixture import pinned_project
from backend.tests.test_studio_content import EXERCISE, provider


@pytest.fixture
def isolated(monkeypatch):
    calls = []

    def exchange(raw):
        body = json.loads(raw)
        assert set(body) == {"function", "cases", "code"}
        calls.append(body)
        results = []
        for args in body["cases"]:
            values, *rest = map(ast.literal_eval, args)
            match body["function"]:
                case "tally":
                    out = dict(Counter(s.lower() for s in values))
                    if "True" in body["code"]:
                        out = dict.fromkeys(out, True)
                case "duration":
                    out = sum(values)
                case "rank":
                    out = sorted(values, reverse=True)
                case "pair":
                    out = tuple(values)
                case "clean_records":
                    out = [x for x in values if x != -999]
                case "goal_status":
                    out = "도달" if values >= rest[0] else "미달"
                case _:
                    pytest.fail("unexpected target")
            results.append({"value": repr(out)})
        return results

    monkeypatch.setenv("COURSEWORK_RUNNER_ENABLED", "1")
    monkeypatch.setattr(cpython, "_exchange", exchange)
    monkeypatch.setattr(legacy, "evaluate_function", lambda *_: pytest.fail("legacy execution"))
    monkeypatch.setattr(legacy, "function", lambda *_: pytest.fail("legacy syntax filter"))
    return calls


def test_python_generation_storage_and_all_three_steps(isolated):
    smoke.verify()
    # Authored cases run once. The preview is an already validated final test.
    assert [len(c["cases"]) for c in isolated] == [3, 1, 2, 3, 2]


def test_initial_pool_request_uses_department_rotation_and_repairs_only_real_failures(isolated, monkeypatch):
    reviews = []

    def review(body):
        assert studio.STUDIO_EXAMPLE_GUIDE not in str(body)
        reviews.append(body["submission"])
        return studio_review_result(body)

    bad = {**smoke.TASK, "blank_line": 1}
    requests = provider(monkeypatch, [bad, smoke.TASK], review)

    async def accept(project):
        assert project["runner_version"] == cpython.VERSION
        return False

    result, = asyncio.run(studio.generate_candidates("음악", "INTERMEDIATE", count=1, on_candidate=accept))
    first, repaired = requests
    assert "repair_feedback" not in first
    assert first["interest"] == repaired["interest"] == "음악\n" + studio.STUDIO_EXAMPLE_GUIDE
    assert "문자열 키" in first["interest"] and "기대값" in first["interest"]
    assert "while" not in first["interest"] and first["concept"] == "auto"
    assert result["themeInterest"] == "음악"
    assert studio.STUDIO_EXAMPLE_GUIDE not in str(result)
    assert repaired["concept"] == smoke.TASK["concept"]
    assert "blank_line" in repaired["repair_feedback"]
    assert all(word not in repaired["repair_feedback"] for word in ("append만", "금지", "실행기 문법"))
    assert len(reviews) == 2 and all("from collections import Counter" in code for code in reviews)
    assert result["generation"]["attempts"] == 2
    assert "Counter" not in json.dumps(result)


def test_boundary_probes_and_sorted_keyword_use_cpython(isolated):
    task = {**EXERCISE, "title": "숫자 내림차순 정렬", "story": "목록을 내림차순으로 정렬합니다.",
            "intent": "빈 목록이면 []을 반환하세요.", "signature": "def rank(xs):",
            "solution": "def rank(xs):\n    return sorted(xs, reverse=True)",
            "tests": ["assert rank([2,1])==[2,1]", "assert rank([5])==[5]", "assert rank([4,7])==[7,4]"]}
    core = studio._analysis(task, ["반복문"])
    assert "오름차순" not in core["intent"]
    assert {"args": [[]], "output": []} in core["cases"]
    assert any(call["cases"] == [["[]"]] for call in isolated)
    assert any(call["cases"] == [["[1, 2]"]] for call in isolated)


def test_non_json_literal_is_never_silently_changed_by_storage(isolated):
    task = {**EXERCISE, "signature": "def pair(xs):", "solution": "def pair(xs):\n    return tuple(xs)",
            "tests": ["assert pair([2,1])==(2,1)", "assert pair([5])==(5,)", "assert pair([])==()"]}
    with pytest.raises(RejectedExercise, match="unusable_tests") as exc:
        studio._analysis(task, ["반복문"])
    assert "JSON" in exc.value.feedback
    assert not isolated


@pytest.mark.parametrize("invalid", [
    "assert duration((4, 2)) == 6", "assert duration([{1: 2}]) == 1",
    "assert duration([1,2]) == {1: 2}", "assert duration([1,2]) == [{1, 2}]",
])
def test_studio_preflights_all_literal_types_before_any_execution(isolated, invalid):
    task = {**EXERCISE, "tests": [*EXERCISE["tests"], invalid]}
    with pytest.raises(RejectedExercise, match="unusable_tests") as exc:
        studio._analysis(task, ["반복문"])
    assert "JSON" in exc.value.feedback
    assert not isolated


def test_repair_uses_actual_typed_mismatch_without_changing_expected_or_logging_values(
        isolated, monkeypatch, caplog):
    bad = {**EXERCISE, "tests": [*EXERCISE["tests"], "assert duration([9527, 3]) == 9531"]}
    requests = provider(monkeypatch, [bad, EXERCISE])
    result, = asyncio.run(studio.generate_candidates("음악", "BEGINNER", count=1))
    assert result["generation"]["attempts"] == 2
    assert len(isolated) == 2 and [len(call["cases"]) for call in isolated] == [4, 3]
    detail = requests[1]["repair_feedback"]
    assert all(text in detail for text in ("9527", "9531", "9530"))
    assert all(text not in caplog.text for text in ("9527", "9531", "9530"))
    assert len(detail) <= 700 and "repair_feedback" not in requests[0]


def test_first_draft_mismatched_type_is_rejected_even_when_values_compare_equal(isolated):
    task = {**EXERCISE, "tests": [*EXERCISE["tests"], "assert duration([1]) == True"]}
    with pytest.raises(RejectedExercise, match="unusable_tests") as exc:
        studio._analysis(task, ["반복문"])
    assert "True" in exc.value.counterexample and "실제" in exc.value.counterexample
    assert len(isolated) == 1


def test_stale_examples_never_reach_a_changed_draft_or_a_replacement_goal(isolated, monkeypatch):
    bad = [{**EXERCISE, "tests": [*EXERCISE["tests"], f"assert duration([{value}]) == 2"]}
           for value in (9021, 9022, 9023)]
    requests = provider(monkeypatch, [*bad, EXERCISE])
    asyncio.run(studio.generate_candidates("음악", "BEGINNER", count=1))
    first, second, replacement = [r["repair_feedback"] for r in requests[1:]]
    assert "9021" in first and "9021" not in second and "9022" in second
    assert "목표 교체" in replacement and "902" not in replacement
    assert "검산" in replacement


@pytest.mark.parametrize("tests", [
    ["assert duration([3]) == 3"] * 3,
    [*EXERCISE["tests"], "assert total([3]) == 3"],
    [*EXERCISE["tests"], "assert duration([3], 1) == 3"],
])
def test_studio_rejects_duplicate_only_or_invalid_calls_before_execution(isolated, tests):
    with pytest.raises(RejectedExercise):
        studio._analysis({**EXERCISE, "tests": tests}, ["반복문"])
    assert not isolated


def test_studio_execution_error_identifies_the_failing_case(isolated, monkeypatch):
    monkeypatch.setattr(cpython, "_exchange", lambda raw: [
        {"value": "0"}, {"error": "runtime_error"}, {"value": "6"},
    ])
    with pytest.raises(RejectedExercise, match="unusable_tests") as exc:
        studio._analysis(EXERCISE, ["반복문"])
    assert "예시 2" in exc.value.feedback and "RuntimeError" in exc.value.feedback


def test_old_projects_accept_python_and_new_ones_never_fall_back(isolated, monkeypatch):
    card, _ = studio._build_candidate(EXERCISE, ["반복문"], "음악", [], {}, [])
    legacy_card = dict(card)
    legacy_card.pop("runner_version")
    code = "def duration(values):\n    return sum({i: x for i, x in enumerate(values)}.values())"
    assert studio.check_step(legacy_card, 2, code, [code, code])["passed"]
    assert isolated[-1]["code"] == code
    monkeypatch.delenv("COURSEWORK_RUNNER_ENABLED")
    with pytest.raises(cpython.RunnerUnavailable):
        studio.check_step(card, 0, code, [])


def test_old_connected_pipeline_runs_prior_answers_inside_sandbox(isolated):
    core = studio._analysis(EXERCISE, ["반복문"])
    card = pinned_project("goal", core, "음악", [], {})
    prior = ["def clean_records(records):\n    return [x for x in records if x != -999]", EXERCISE["solution"]]
    final = "def goal_status(value, target):\n    return '도달' if value >= target else '미달'"
    verdict = studio.check_step(card, 2, final, prior)
    assert verdict["passed"] and verdict["output"] == card["scenarios"][0]["output"]
    assert [call["code"] for call in isolated[-3:]] == [*prior, final]


def test_semantic_duplicate_probe_uses_full_sandbox_source(isolated):
    first = studio._Reference(ast.parse(smoke.SOURCE).body[-1], [{"args": [["A"]], "output": {"a": 1}}],
                              smoke.SOURCE)
    second = studio._Reference(ast.parse(EXERCISE["solution"]).body[0], [{"args": [[]], "output": 0}],
                               EXERCISE["solution"])
    assert not studio._similar_reference(first, second)
    assert isolated[-1]["code"] == smoke.SOURCE


def test_runner_outage_does_not_turn_into_five_repairs(isolated, monkeypatch):
    def down(body):
        raise cpython.RunnerUnavailable()

    monkeypatch.setattr(cpython, "_exchange", down)
    requests = provider(monkeypatch, [smoke.TASK])
    with pytest.raises(cpython.RunnerUnavailable):
        asyncio.run(studio.generate_candidates("음악", "INTERMEDIATE", count=1))
    assert len(requests) == 1


@pytest.mark.parametrize("recover", [True, False])
def test_fast_broker_503_reuses_same_draft_and_releases_slot(monkeypatch, recover):
    delays = []
    sent = []

    def temporary(request):
        assert cpython._broker_slot.locked()
        sent.append(request.content)
        if recover and len(sent) == 2:
            return httpx.Response(200, json={"results": [{"value": v} for v in ("0", "3", "6")]})
        return httpx.Response(503)

    def wait(delay):
        assert not cpython._broker_slot.locked()
        delays.append(delay)

    monkeypatch.setenv("COURSEWORK_RUNNER_ENABLED", "1")
    monkeypatch.setenv("COURSEWORK_RUNNER_UDS", "/run/ccleccle-runner/runner.sock")
    monkeypatch.setattr(studio, "sleep", wait)
    monkeypatch.setattr(httpx, "HTTPTransport", lambda **kwargs: httpx.MockTransport(temporary))
    requests = provider(monkeypatch, [EXERCISE])
    run = studio.generate_candidates("음악", "INTERMEDIATE", count=1)
    if recover:
        project, = asyncio.run(run)
        assert project["generation"]["attempts"] == 1 and delays == [1]
    else:
        with pytest.raises(cpython.RunnerUnavailable):
            asyncio.run(run)
        assert delays == [1, 2, 3]
    assert len(requests) == 1 and len(set(sent)) == 1


def test_slow_503_does_not_replay_a_long_running_batch(monkeypatch):
    clock = iter([0, 0, 2])
    monkeypatch.setattr(studio, "monotonic", lambda: next(clock))
    monkeypatch.setattr(studio, "sleep", lambda _: pytest.fail("unexpected retry"))

    def unavailable(*_args):
        raise cpython.RunnerServiceUnavailable()

    monkeypatch.setattr(studio.studio_python, "evaluate", unavailable)
    with pytest.raises(cpython.RunnerServiceUnavailable):
        studio._run_reference(EXERCISE["solution"], "duration", [[[]]])
