"""Execute the published blanks and catch grading regressions against upstream examples."""

import json
from pathlib import Path

import pytest

from backend.app.integrations.coursework_runner import run_tests


PROJECTS = Path(__file__).resolve().parents[2] / "content" / "projects"


def project_step(slug, step_id):
    path = PROJECTS / f"exercism-{slug}-v1.json"
    assert path.is_file(), f"Missing course content for {slug}"
    steps = json.loads(path.read_text(encoding="utf-8"))["steps"]
    return next(step for step in steps if step["id"] == step_id)


@pytest.mark.parametrize(("slug", "step_id", "cases"), [
    ("darts", "distance", ["assert squared_distance(-5, 0) == 25", "assert squared_distance(3, 4) == 25"]),
    ("darts", "rings", ["assert dart_score(0, -1) == 10", "assert dart_score(-5, 0) == 5",
                        "assert dart_score(0, 10) == 1", "assert dart_score(-9, 9) == 0"]),
    ("high-scores", "latest", ["assert latest([100, 0, 90, 30]) == 30", "assert latest([40]) == 40"]),
    ("high-scores", "best", ["assert personal_best([40, 100, 70]) == 100", "assert personal_best([40]) == 40"]),
    ("high-scores", "podium", ["assert top_three([40, 20, 40, 30]) == [40, 40, 30]",
                              "assert top_three([30, 70]) == [70, 30]"]),
])
def test_exercism_blank_completes_working_example(slug, step_id, cases):
    step = project_step(slug, step_id)
    source = step["code"].replace("___", step["quiz"]["answer"])
    assert run_tests(source, cases)["passed"] == len(cases)


@pytest.mark.parametrize(("slug", "step_id", "wrong"), [
    ("leap", "calendar", "def leap_year(year):\n    return year % 4 == 0"),
    ("difference-of-squares", "difference", "def difference_of_squares(n):\n    return 0"),
])
def test_exercism_grading_rejects_partial_solution(slug, step_id, wrong):
    quiz = project_step(slug, step_id)["quiz"]
    assert run_tests(quiz["answer"], quiz["tests"])["passed"] == len(quiz["tests"])
    assert 0 < run_tests(wrong, quiz["tests"])["passed"] < len(quiz["tests"])
