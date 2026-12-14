import json

import pytest

from backend.app import studio_python as studio
from backend.app.integrations import coursework_cpython as cpython
from backend.app.integrations.coursework_runner import UnsupportedProgram


def test_literal_case_retains_types_and_never_sends_reference_values(monkeypatch):
    function, args, expected = studio.test_case("assert label({1: ('a', True)}, {3}) == {'N': 'hidden'}")
    assert (function, args, expected) == ("label", [{1: ("a", True)}, {3}], {"N": "hidden"})
    code = "def label(items, ids):\n    return {'N': f'{len(items)}'}"

    def broker(body):
        assert json.loads(body) == {"code": code, "function": function,
                                    "cases": [["{1: ('a', True)}", "{3}"], ["{}", "set()"]]}
        return [{"value": "{'N': '1'}"}, {"value": "{'N': '0'}"}]

    monkeypatch.setattr(cpython, "_exchange", broker)
    assert studio.evaluate(code, function, [args, [{}, set()]]) == [{"N": "1"}, {"N": "0"}]


@pytest.mark.parametrize("literal", [
    "assert label(boom()) == 1", "assert label(1) == boom()", "assert label(1) != 1",
    "assert label(x=1) == 1", "assert label(1) == 1\nother()", "assert label(1e999) == 1",
])
def test_assertions_are_literal_only(literal):
    with pytest.raises(UnsupportedProgram):
        studio.test_case(literal)


def test_matches_is_type_strict_and_json_safe_requires_lossless_roundtrip():
    assert studio.matches({"a": [(1, {2})], "b": True}, {"b": True, "a": [(1, {2})]})
    assert not studio.matches({1: True}, {True: True})
    assert not studio.matches({"x": [1]}, {"x": [True]})
    assert not studio.matches([1], (1,))
    assert not studio.matches(0, 0.0)
    assert studio.json_safe({"한글": [1, True, None, -2.5, {"nested": []}]})
    for value in ({1: 0}, (1,), {"x": {1}}, float("nan"), float("inf"), ["\ud800"]):
        assert not studio.json_safe(value)


@pytest.mark.parametrize(("error", "label"), [("timeout", "TimeoutError"), ("runtime_error", "RuntimeError"),
                                              ("syntax_error", "SyntaxError"), ("invalid_result", "InvalidResult"),
                                              ("output_limit", "OutputLimit")])
def test_learner_failure_has_case_index(monkeypatch, error, label):
    monkeypatch.setattr(cpython, "_exchange", lambda _: [{"value": "None"}, {"error": error}])
    with pytest.raises(studio.ExecutionError) as exc:
        studio.evaluate("def f(x): pass", "f", [[1], [2]])
    assert exc.value.index == 1 and exc.value.error == label


@pytest.mark.parametrize("results", [[], [{"value": "123"}, {"value": "123"}], [{"error": "other"}],
                                     [{"value": "None", "error": "timeout"}], [{"value": 1}], [None]])
def test_malformed_broker_reply_is_not_a_learner_failure(monkeypatch, results):
    monkeypatch.setattr(cpython, "_exchange", lambda _: results)
    with pytest.raises(cpython.RunnerUnavailable):
        studio.evaluate("def f(): pass", "f", [[]])


def test_invalid_literal_from_sandbox_is_not_executed(monkeypatch):
    monkeypatch.setattr(cpython, "_exchange", lambda _: [{"value": "boom()"}])
    with pytest.raises(studio.ExecutionError) as exc:
        studio.evaluate("def f(): pass", "f", [[]])
    assert exc.value.error == "InvalidResult"


def test_adapter_checks_limits_before_contacting_broker(monkeypatch):
    monkeypatch.setattr(cpython, "_exchange", lambda _: pytest.fail("invalid request sent"))
    for name, args in [("def", [[]]), ("a.b", [[]]), ("f", []), ("f", [[]] * 25), ("f", [[1] * 17]),
                       ("f", [[["a" * 200] * 10]]), ("f", [["한" * 256] * 16] * 9)]:
        with pytest.raises(UnsupportedProgram):
            studio.evaluate("def f(): pass", name, args)
    with pytest.raises(UnsupportedProgram):
        studio.evaluate("x" * 8001, "f", [[]])


def test_all_clients_treat_sandbox_queue_timeout_as_unavailable(monkeypatch):
    monkeypatch.setenv("COURSEWORK_RUNNER_ENABLED", "1")
    monkeypatch.setattr(cpython, "QUEUE_SECONDS", 0.01)
    monkeypatch.setattr(cpython, "_send", lambda _: pytest.fail("sent while occupied"))
    with cpython._broker_slot:
        with pytest.raises(cpython.RunnerUnavailable):
            studio.evaluate("def f(): pass", "f", [[]])
        with pytest.raises(cpython.RunnerUnavailable):
            cpython.run_tests("def f(): pass", ["assert f() == None"])
        with pytest.raises(cpython.RunnerUnavailable):
            cpython.run_console("print(1)")


def test_sandbox_slot_is_released_on_transport_failure_and_success(monkeypatch):
    def unavailable(_):
        assert cpython._broker_slot.locked()
        raise cpython.RunnerUnavailable()

    monkeypatch.setattr(cpython, "_send", unavailable)
    with pytest.raises(cpython.RunnerUnavailable):
        studio.evaluate("def f(): pass", "f", [[]])
    assert not cpython._broker_slot.locked()
    monkeypatch.setattr(cpython, "_send", lambda _: [{"value": "None"}])
    assert studio.evaluate("def f(): pass", "f", [[]]) == [None]
    assert not cpython._broker_slot.locked()
