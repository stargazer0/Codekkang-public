import json
from pathlib import Path

import pytest

from backend.app.interest_projects import VARIANT_COUNT, build_project
from backend.app.integrations.coursework_runner import run_tests


@pytest.mark.parametrize("sequence", range(3))
def test_both_levels_complete_the_same_product(sequence):
    beginner = build_project("야구", "BEGINNER", "private-one", sequence)
    advanced = build_project("야구", "INTERMEDIATE", "private-two", sequence)
    registered = json.loads((Path(__file__).resolve().parents[2] / "content" / "concepts.json").read_text("utf-8"))
    concepts = {item["id"] for item in registered["concepts"]}
    assert beginner["overview"] == advanced["overview"]
    assert len(beginner["steps"]) == len(advanced["steps"]) == 3
    assert len({s["quiz"]["id"] for s in advanced["steps"]}) == 3
    for guided, independent in zip(beginner["steps"], advanced["steps"], strict=True):
        blank, function = guided["quiz"], independent["quiz"]
        assert guided["conceptId"] == independent["conceptId"] and guided["conceptId"] in concepts
        assert blank["kind"] == "blank" and function["kind"] == "function"
        assert guided["code"].count("___") == 1
        completed = guided["code"].replace("___", blank["answer"])
        assert completed == function["answer"]
        assert completed.startswith(function["signature"])
        tests = function["tests"]
        assert len(tests) >= 4 and len(set(tests)) == len(tests)
        assert run_tests(completed, tests)["passed"] == len(tests)
        assert run_tests(function["signature"] + "\n    return 0", tests)["passed"] < len(tests)


def test_domain_specific_language_and_distinct_project_outputs():
    projects = [build_project("야구", "BEGINNER", "my-project", n) for n in range(VARIANT_COUNT)]
    assert len({p["title"] for p in projects}) == VARIANT_COUNT
    assert len({p["steps"][-1]["code"].splitlines()[0] for p in projects}) == VARIANT_COUNT
    assert "이닝" in projects[0]["overview"] and "득점" in projects[0]["overview"]
    assert projects[0]["steps"][0]["quiz"]["answer"] == "sum"
    assert "[3, 2, 1]" in projects[0]["overview"]
    music = build_project("음악", "BEGINNER", "my-music", 0)
    assert "득점" not in music["overview"] and "공연" in music["overview"]
    assert music["steps"][-1]["id"] != projects[0]["steps"][-1]["id"]


def test_aliases_match_whole_english_words():
    assert "이닝" in build_project("MLB 야구 팬", "BEGINNER", "my-project", 0)["title"]
    assert "전시판" not in build_project("earth science", "BEGINNER", "my-project", 0)["title"]
    assert "체험전" in build_project("earth science", "BEGINNER", "my-project", 0)["title"]


def test_free_text_stays_out_of_code_and_private_grading_inputs():
    interest = '공룡 & 종이접기 "<새로운 주제>"'
    for n in range(VARIANT_COUNT):
        project = build_project(interest, "INTERMEDIATE", "my-project", n)
        assert interest in project["title"] and interest in project["overview"]
        assert project == build_project(interest, "INTERMEDIATE", "my-project", n)
        for step in project["steps"]:
            quiz = step["quiz"]
            for field in (step["code"], quiz["answer"], quiz["signature"], *quiz["tests"]):
                assert interest not in field


@pytest.mark.parametrize("level,sequence", [("ADVANCED", 0), ("BEGINNER", -1), ("INTERMEDIATE", 3)])
def test_invalid_variant_or_level_is_rejected(level, sequence):
    with pytest.raises(ValueError):
        build_project("야구", level, "my-project", sequence)
