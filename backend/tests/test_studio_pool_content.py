import asyncio
from itertools import combinations

import pytest

from backend.app import studio_content as studio
from backend.app.integrations import coursework_runner as runner
from backend.app.interest_projects import LESSONS
from backend.tests.test_studio_content import provider


EXERCISES = tuple(exercise for lesson in LESSONS for exercise in lesson if exercise.id != "fits")


@pytest.mark.parametrize("interest,level", [("야구", "BEGINNER"), ("앰비언트 음악", "INTERMEDIATE")])
def test_fallback_projects_are_distinct_and_pass_all_stages(interest, level):
    from backend.app.studio_pool_fallback import fallback_candidates

    exercises = {exercise.scaffold.splitlines()[0]: exercise for exercise in EXERCISES}
    snapshots = fallback_candidates(interest, level, "same-round")
    assert len(snapshots) == len({s["title"] for s in snapshots}) == 6
    assert fallback_candidates(interest, level, "same-round") == snapshots
    references = []
    for snapshot in snapshots:
        assert interest in snapshot["summary"]
        assert len(snapshot["steps"]) == 3
        exercise = exercises[snapshot["steps"][0]["starterCode"].splitlines()[0]]
        solution = exercise.scaffold.replace("___", exercise.missing)
        for index in range(3):
            assert studio.check_step(snapshot, index, solution, [solution] * index)["passed"]
        assert solution not in str(studio.public_project(snapshot))
        references.append((runner.function(solution), snapshot["steps"][-1]["cases"]))
    assert not any(studio._similar_reference(a, b) for a, b in combinations(references, 2))


def test_ai_pool_uses_six_distinct_exercises_and_retries_earlier_duplicate(monkeypatch):
    def candidate(exercise):
        return {
            "concept": "연산",
            "concepts": ["연산"],
            "title": exercise.title,
            "story": "동아리 활동의 수치 기록을 분석합니다.",
            "intent": exercise.function_task,
            "signature": exercise.scaffold.splitlines()[0],
            "solution": exercise.scaffold.replace("___", exercise.missing),
            "blank_line": 2,
            "tests": list(exercise.tests),
        }

    first, second, third, fourth, fifth, sixth, *_ = (
        candidate(exercise) for exercise in EXERCISES if exercise.id != "board"
    )
    requests = provider(monkeypatch, [first, second, third, first, fourth, fifth, sixth])
    snapshots = asyncio.run(studio.generate_candidates("동아리", "BEGINNER", count=6))
    assert len(snapshots) == len({s["title"] for s in snapshots}) == 6
    assert len(requests) == 7
    assert "다른" in requests[4]["repair_feedback"]
    assert len({request["concept"] for request in requests if request["concept"] != "auto"}) >= 4


@pytest.mark.parametrize("level", ["BEGINNER", "INTERMEDIATE"])
def test_rotation_catalog_has_eighteen_distinct_gradable_tasks(level):
    from backend.app.studio_exercises import EXERCISES as additional, alternatives
    from backend.app.studio_rotation import _card_keys

    sources = [lesson.scaffold.replace("___", lesson.missing) for lesson in EXERCISES]
    sources.extend(item.solution for item in additional)
    cards = list(alternatives("영화", level))
    assert len(cards) == 18
    seen = set()
    for card, solution in zip(cards, sources, strict=True):
        keys = _card_keys(card)
        assert keys.isdisjoint(seen)
        seen.update(keys)
        assert "영화" in card["summary"]
        assert solution not in str(card)
        for index in range(3):
            assert studio.check_step(card, index, solution, [solution] * index)["passed"]


def test_different_ai_examples_with_the_same_calculation_share_an_operation():
    from backend.tests.test_studio_generation import TOTAL, LOOP_TOTAL

    first, _ = studio._build_candidate(TOTAL, ["반복문"], "음악", [], {}, [])
    revised = {**LOOP_TOTAL, "tests": [
        "assert volume([3]) == 3", "assert volume([1, 2, 4]) == 7", "assert volume([]) == 0",
    ]}
    second, _ = studio._build_candidate(revised, ["반복문"], "음악", [], {}, [])
    assert first["generation"]["operationKey"] == second["generation"]["operationKey"]
