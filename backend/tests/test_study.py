from datetime import date, timedelta

from backend.app.study import live_streak, streak_result, suggest


def test_streak_requires_full_quest_day_and_can_bridge_exactly_one_missed_day():
    day = date(2026, 12, 12)
    assert live_streak(day, day, 6, 0) == 6
    assert streak_result(day, day - timedelta(days=1), 6, 2) == (7, 2, False)
    assert streak_result(day, day - timedelta(days=2), 6, 2) == (7, 1, True)
    assert streak_result(day, day - timedelta(days=2), 6, 0) == (1, 0, False)
    assert streak_result(day, day - timedelta(days=3), 6, 2) == (1, 2, False)
    assert live_streak(day, day - timedelta(days=3), 6, 2) == 0


def test_suggestions_use_recent_accuracy_bounds_and_dismissal():
    assert suggest(1, [True]*4)["direction"] is None
    assert suggest(2, [True]*4+[False])["suggested"] == 3
    assert suggest(2, [True]*3+[False]*7)["suggested"] == 1
    assert suggest(2, [False]*5, dismissed=True)["suggested"] is None
    assert suggest(3, [True]*5)["direction"] is None
    assert suggest(1, [False]*5)["direction"] is None
    assert suggest(0, [True]*5)["direction"] is None


def test_console_is_runner_only_and_output_is_data(monkeypatch):
    import json
    import pytest
    from backend.app.integrations import coursework_cpython as runner

    monkeypatch.delenv("COURSEWORK_RUNNER_ENABLED", raising=False)
    with pytest.raises(runner.RunnerUnavailable):
        runner.run_console("print(1)")
    monkeypatch.setenv("COURSEWORK_RUNNER_ENABLED", "1")

    def stub(raw):
        payload = json.loads(raw)
        assert payload["function"] == "console" and payload["cases"] == [[]]
        assert "print(1)" in payload["code"]
        return [{"value": repr("1\n")}]

    monkeypatch.setattr(runner, "_exchange", stub)
    assert runner.run_console("print(1)")["output"] == "1\n"
    monkeypatch.setattr(runner, "_exchange", lambda _: [{"value": "not-a-string"}])
    with pytest.raises(runner.RunnerUnavailable):
        runner.run_console("pass")


def test_detail_from_grade_reveals_feedback_but_no_reference_or_private_cases():
    from backend.app.api.coursework import CourseworkGrade

    grade = CourseworkGrade.public({
        "score": 40, "verdict": "오류", "feedback": "retry", "fixed_code": "private",
        "items": [{"item": "accuracy", "earned": 40, "max": 100, "reason": "edge cases"}],
        "run_result": {"total": 3, "passed": 1, "failures": ["private"]},
        "errors": [{"line": 2, "explanation": "return early"}],
        "improvements": [{"explanation": "initialize first"}],
        "concepts_to_review": [{"concept": "함수"}],
    })
    assert grade.wrong_lines[0].line == 2 and grade.criteria[0].points == 40
    assert grade.better_approach == "initialize first" and grade.missing_concepts == ["함수"]
    assert not grade.requirements[0].met and "private" not in grade.model_dump_json()
