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
        references.append(studio._Reference(runner.function(solution), snapshot["steps"][-1]["cases"]))
    assert not any(studio._similar_reference(a, b) for a, b in combinations(references, 2))


def test_movie_fallback_uses_film_terms_for_each_actual_calculation():
    from backend.app.studio_pool_fallback import fallback_candidates

    initial_cards = fallback_candidates("영화", "BEGINNER", "movie-regression-1")[:3]
    by_function = {candidate["steps"][0]["functionName"]: candidate for candidate in initial_cards}

    remaining = by_function["leftover"]
    assert remaining["title"] == "미니 상영회 편성표 · 남은 상영 시간 계산하기"
    assert "재생을 마친 소개 영상" in remaining["summary"]
    assert "남은 상영 시간" in remaining["summary"]
    assert "영상 수" not in remaining["summary"]
    for step in remaining["steps"]:
        instructions = step["instructions"]
        assert "남은 상영 시간" in instructions and "분" in instructions
        assert "budget" in instructions and "used" in instructions
        assert "묶음" not in instructions and "자원" not in instructions
    assert {"args": [8, [3, 2]], "output": 3} in remaining["steps"][-1]["cases"]

    popular = by_function["highlights"]
    assert popular["title"] == "관객이 고른 명장면 · 상영할 장면 수와 최다 득표 장면 번호 구하기"
    assert "최다 득표 장면" in popular["summary"]
    for step in popular["steps"]:
        instructions = step["instructions"]
        assert "최소 득표 수 limit" in instructions
        assert "[선정된 장면 수, 최다 득표 장면 번호]" in instructions
        assert "1부터" in instructions and "동점이면" in instructions and "[0, 0]" in instructions
        assert "대표 번호" not in instructions and "기록 수" not in instructions
    assert {"args": [[3, 6, 6, 4], 4], "output": [3, 2]} in popular["steps"][-1]["cases"]
    assert {"args": [[], 3], "output": [0, 0]} in popular["steps"][-1]["cases"]


def test_baseball_and_game_copy_use_the_subject_and_unit_naturally():
    from backend.app.studio_pool_fallback import fallback_candidates

    baseball = {card["steps"][0]["functionName"]: card
                for card in fallback_candidates("야구", "BEGINNER", "baseball-copy-0")}
    assert "홈팀의 득점 기록을 모아" in baseball["total"]["summary"]
    assert "이닝별 득점" in baseball["total"]["steps"][-1]["instructions"]
    assert "총 득점 차이" in baseball["margin"]["summary"]
    assert "투구 가능 횟수에 해당하는 정수" in baseball["leftover"]["steps"][-1]["instructions"]

    game = {card["steps"][0]["functionName"]: card
            for card in fallback_candidates("게임", "INTERMEDIATE", "baseball-copy-0")}
    assert "지나온 방에서 쓴 횃불 수 목록" in game["leftover"]["summary"]
    assert "남은 횃불 수입니다" in game["leftover"]["summary"]
    assert "필요한 양이 남은 양보다 크면 즉시 멈추세요" in game["plan"]["steps"][-1]["instructions"]


def test_fallback_maps_each_candidate_to_one_interest_in_each_half():
    from backend.app.studio_pool_fallback import fallback_candidates

    movies = {"작품 투표 전시판", "관객이 고른 명장면", "미니 상영회 편성표"}
    baseball = {"이닝 전광판", "강타자의 하이라이트 필름", "불펜 투구 계획표"}
    music = {"앵코르 투표판", "라이브 음반 선곡표", "막차 전 세트리스트"}
    title_by_topic = {"영화": movies, "야구": baseball, "음악": music}
    candidates = fallback_candidates("영화, 야구, 음악", "INTERMEDIATE", "multi-theme")
    assert len({candidate["steps"][0]["functionName"] for candidate in candidates}) == 6
    for half in [candidates[:3], candidates[3:]]:
        assert {candidate["themeInterest"] for candidate in half} == set(title_by_topic)
    for candidate in candidates:
        topic = candidate["themeInterest"]
        assert candidate["summary"].startswith(f"‘{topic}’")
        assert candidate["title"].split(" · ", 1)[0] in title_by_topic[topic]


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
