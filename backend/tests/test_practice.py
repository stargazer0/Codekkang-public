from contextlib import nullcontext
from datetime import date, datetime
import json
from unittest.mock import Mock

import pytest
from fastapi import HTTPException

from backend.app import study, words_notes
from backend.app.api import practice
from backend.app.integrations import coursework_cpython as runner
from backend.app.practice_grading import grade_task, task_tests


def test_daily_rotation_hides_answers_and_uses_real_keys():
    words = [{"term": f"term-{i}", "id": str(i), "meaning": f"meaning-{i}"} for i in range(5)]
    groups = {key: row["quiz"] for key, row in practice.LESSONS.items()}
    first = practice.daily_questions(date(2026, 12, 12), words, groups)
    second = practice.daily_questions(date(2026, 12, 13), words, groups)
    assert len(first) == 3
    assert [q["ref"] for q in first] != [q["ref"] for q in second]
    for q in first + second:
        public = practice.public_question(q)
        assert "answer" not in public and "explain" not in public
        assert practice.check(q, q["answer"])["correct"]
        assert not practice.check(q, (q["answer"] + 1) % len(q["options"]))["correct"]
        with pytest.raises(HTTPException):
            practice.check(q, -1)


def test_design_answers_and_flow_are_verified():
    scenario = practice.DESIGNS["design_library"]
    order = list("abcdef")
    answers = [1, 0, 2, 1]
    assert practice.grade_design(scenario, answers, order)["passed"]
    assert not practice.grade_design(scenario, [0] * 4, order)["passed"]
    assert not practice.grade_design(scenario, answers, order[::-1])["passed"]
    with pytest.raises(HTTPException):
        practice.grade_design(scenario, answers, order[:-1] + ["a"])


def test_task_bank_has_valid_distinct_private_tests_and_both_hints():
    assert len(practice.TASKS) == 22
    for task, parent in practice.TASKS.values():
        tests = task_tests(task)
        assert len(tests) == len(task["examples"]) + task["hidden_count"]
        assert len(set(tests)) == len(tests)
        assert len({runner.parse_case(test).function for test in tests}) == 1
        assert [practice.hint_for(task, level)["level"] for level in [1, 2]] == [1, 2]


def test_task_grade_checks_code_and_never_returns_hidden_cases(monkeypatch):
    monkeypatch.delenv("COURSEWORK_RUNNER_ENABLED", raising=False)
    task, parent = practice.TASKS["t_algo_min"]
    result = grade_task(task, "def find_min(nums):\n    return nums[0]", [])
    assert not result["passed"] and result["results"][-1]["hidden"]
    assert "expected" not in result["results"][-1]
    correct = "def find_min(nums):\n    x = nums[0]\n    for n in nums:\n        if n < x:\n            x = n\n    return x"
    assert grade_task(task, correct, [])["passed"]
    blocked = grade_task(task, "def find_min(nums):\n    return min(nums)", [])
    assert not blocked["passed"] and blocked["line"] == 2


def test_updated_question_rejects_stale_submission():
    q = practice.LESSONS["algo_max"]["quiz"][0]
    with pytest.raises(HTTPException) as error:
        practice.check({**q, "question": "changed"}, 1, practice.revision(q))
    assert error.value.status_code == 409


def test_trial_steps_derive_completion_from_individual_task_passes():
    project = practice.PROJECTS["proj_cafe"]
    earlier = {"steps": list(practice.STEPS[:4])}
    done = {t["id"] for t in project["tasks"][:-1]}
    partial = practice.progress(project, earlier, done)
    assert not partial["completed"] and partial["next_step"] == "tasks"
    done.add(project["tasks"][-1]["id"])
    complete = practice.progress(project, earlier, done)
    assert complete["completed"] and complete["next_step"] == "final"
    assert complete["steps_done"].count("tasks") == 1
    assert practice.progress(project, {"steps": list(practice.STEPS)}, done)["next_step"] is None


def test_all_static_catalog_keys_are_in_range_and_have_valid_feedback():
    for lesson in practice.LESSONS.values():
        for q in lesson["quiz"]:
            assert q["explain"] and 0 <= q["answer"] < len(q["options"])
    for scenario in practice.DESIGNS.values():
        choices = [q["answer"] for q in scenario["decisions"]]
        assert set(scenario["order"]) == {block["id"] for block in scenario["flow"]["blocks"]}
        assert practice.grade_design(scenario, choices, scenario["order"])["passed"]
    for project in practice.PROJECTS.values():
        for function in project["blueprint"]["functions"]:
            assert function["name"].split("(")[0] in practice.EXPLANATIONS


def test_runner_unavailable_does_not_mint_grades(monkeypatch):
    def down(*args):
        raise runner.RunnerUnavailable()

    monkeypatch.setenv("COURSEWORK_RUNNER_ENABLED", "1")
    monkeypatch.setattr(runner, "run_tests", down)
    task, _ = practice.TASKS["t_algo_min"]
    with pytest.raises(HTTPException) as error:
        grade_task(task, task["starter"], [])
    assert error.value.status_code == 503


def test_wrong_design_note_preserves_graded_flow_and_legacy_detail(monkeypatch):
    scenario = practice.DESIGNS["design_library"]
    order = scenario["order"]
    chosen_flow = order[::-1]
    cursor, learner = Mock(), Mock()
    result_data = {}
    monkeypatch.setattr(practice, "session", lambda *args, **kwargs: nullcontext((cursor, learner)))
    monkeypatch.setattr(study, "record", lambda *args, data, **kwargs: result_data.update(data) or {})

    result = practice.submit_design("design_library", practice.Design(choices=[0] * 4, flow=chosen_flow), None)
    assert not result["passed"] and not result["flow_ok"]
    legacy_detail = {"kind": "design", "items": [], "score": 2, "total": 6, "takeaway": "복습해 보세요."}
    cursor.fetchall.return_value = [
        (2, "design", "design_library", scenario["title"], "흐름도", datetime(2026, 12, 15),
         json.dumps(result_data), 0, 2),
        (1, "design", "design_library", scenario["title"], "흐름도", datetime(2026, 12, 14),
         json.dumps({"flow": chosen_flow, "detail": legacy_detail}), 0, 1),
    ]

    current, legacy = words_notes._event_notes(cursor, 1)
    labels = {block["id"]: block["text"] for block in scenario["flow"]["blocks"]}
    assert current["detail"]["flow"] == {
        "mine": [labels[block] for block in chosen_flow],
        "correct": [labels[block] for block in order],
        "concept": result["flow_concept"],
    }
    assert current["detail"]["items"][0]["concept"] == result["decisions"][0]["concept"]
    assert legacy["detail"] == legacy_detail
