"""Prepare interest-themed Studio snapshots from locally authored exercises."""

from random import Random

from .integrations.coursework_runner import test_case
from .interest_projects import LESSONS, _theme
from .studio_content import _learning_project


_CONCEPTS = {
    "accumulation": "누적 계산",
    "arithmetic": "산술 연산",
    "branching": "조건 분기",
    "variables": "변수 사용",
}


def _snapshot(interest, level, scenario, exercise):
    signature = exercise.scaffold.splitlines()[0]
    examples = [test_case(source) for source in exercise.tests]
    instruction = f"{scenario.measure}를 활용합니다. {exercise.function_task}"
    if level == "BEGINNER":
        instruction += f"\n힌트 · {exercise.hint}"
    core = {
        "title": f"{scenario.title} · {exercise.title}",
        "story": f"‘{interest}’ 프로젝트. {scenario.setup}",
        "intent": instruction,
        "concept": _CONCEPTS[exercise.concept_id],
        "starter": signature + "\n    pass",
        "functionName": examples[0][0],
        "cases": [{"args": args, "output": expected} for _, args, expected in examples],
    }
    project = _learning_project(core, interest, (), {"source": "verified-interest-exercises"})
    project["reason"] = f"검증된 연습 문제입니다. {project['reason']}"
    return project


def fallback_candidates(interest, level, seed):
    """Choose two problems per scenario, with six different skills or calculations."""
    _, scenarios = _theme(interest)
    random = Random(seed)
    projects = []
    for scenario, exercises in zip(scenarios, LESSONS):
        # fits and qualifies both compare two numbers against a cutoff.
        distinct = [exercise for exercise in exercises if exercise.id != "fits"]
        projects.extend(_snapshot(interest, level, scenario, exercise)
                        for exercise in random.sample(distinct, 2))
    random.shuffle(projects)
    return projects
