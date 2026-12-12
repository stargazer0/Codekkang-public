import asyncio

import pytest

from backend.app import studio_content as studio
from backend.app.integrations.coursework_ai import RejectedExercise
from backend.tests.test_studio_content import EXERCISE, LONGEST, provider
from backend.tests.test_studio_pipelines import exercise
from backend.tests.ai_stub import studio_review_result


@pytest.mark.parametrize(("problem", "reason"), [
    ({**LONGEST, "title": "첫 번째 고음 찾기", "story": "리스트에서 가장 높은 음정을 반환하세요."}, "title_operation"),
    (exercise("def longest(notes):", "    return max(notes) if notes else -1",
              [([[-3, -1]], -1), ([[2, 8]], 8), ([[]], -1)]) |
     {"story": "리스트의 값은 음표의 길이를 나타냅니다."}, "physical_input"),
    (exercise("def flag(home_runs, steals):", "    return int(home_runs >= 1)",
              [([2, 0], 1), ([0, 1], 0), ([0, 0], 0)]) |
     {"story": "도루 여부를 판별하기 위해 home_runs가 1 이상이면 1을 반환합니다."}, "metric_role"),
    ({**EXERCISE, "tests": [*EXERCISE["tests"], "assert duration([4]) == 18"]}, "grading_example"),
])
def test_inconsistent_publication_is_rejected_with_a_repair_reason(problem, reason):
    with pytest.raises(RejectedExercise, match=reason):
        studio._analysis(problem, ["반복문"])


def test_regeneration_feedback_includes_the_counterexample_from_the_runner():
    sample = {**EXERCISE, "tests": [*EXERCISE["tests"], "assert duration([4]) == 18"]}
    with pytest.raises(RejectedExercise) as rejected:
        studio._analysis(sample, ["반복문"])
    assert "duration([4])" in rejected.value.feedback
    assert "기대값 18" in rejected.value.feedback and "실제 반환값 4" in rejected.value.feedback


def test_filtering_values_and_filtering_indices_are_the_same_candidate_family(monkeypatch):
    values = exercise("def long_tracks(durations):",
                      "    result = []\n    for value in durations:\n        if value > 240:\n            result.append(value)\n    return result",
                      [([[300]], [300]), ([[5, 300]], [300]), ([[]], [])])
    locations = exercise("def popular(likes):",
                         "    result = []\n    for i in range(len(likes)):\n        if likes[i] >= 10:\n            result.append(i)\n    return result",
                         [([[15]], [0]), ([[0, 12]], [1]), ([[]], [])])
    requests = provider(monkeypatch, [values, locations, LONGEST])
    projects = asyncio.run(studio.generate_candidates("음악", "BEGINNER"))
    assert len(requests) == 3 and "필터" in requests[2]["repair_feedback"]
    assert [p["steps"][-1]["functionName"] for p in projects] == ["long_tracks", "longest"]


def test_adding_a_starting_score_does_not_create_another_learning_objective(monkeypatch):
    initial = exercise("def cumulative(start, runs):",
                       "    total = start\n    for n in runs:\n        total += n\n    return total",
                       [([3, []], 3), ([0, [1, 3]], 4), ([4, [2]], 6)])
    requests = provider(monkeypatch, [EXERCISE, initial, LONGEST])
    projects = asyncio.run(studio.generate_candidates("야구", "BEGINNER"))
    assert "합산" in requests[2]["repair_feedback"]
    assert [p["steps"][-1]["functionName"] for p in projects] == ["duration", "longest"]


def test_semantic_reviewer_compares_the_two_learning_objectives_on_the_second_slot(monkeypatch):
    rejected = []
    def review(body):
        grade = studio_review_result(body)
        pair = next((item for item in grade["items"] if item["item"] == "두 후보 풀이의 차이"), None)
        if pair:
            assert "앞선 후보의 풀이" in body["problem"]["story"] and "sum(values)" in body["problem"]["story"]
            if not rejected:
                rejected.append(body["request_id"])
                pair.update(earned=0, reason="둘 다 같은 규칙을 연습하는 문제입니다.")
                grade.update(score=100-pair["max"], verdict="오류")
        return grade
    requests = provider(monkeypatch, [EXERCISE, LONGEST, LONGEST], review)
    asyncio.run(studio.generate_candidates("음악", "BEGINNER"))
    assert rejected and "같은 규칙" in requests[2]["repair_feedback"]


def test_complete_indexed_series_requires_a_fixture_for_each_position():
    sample = exercise("def compare_innings(a, b):", "    return a == b",
                      [([[1], [2]], False), ([[], []], True), ([[3, 2], [3, 2]], True)])
    with pytest.raises(RejectedExercise, match="input_length"):
        studio._analysis(sample | {"story": "1회부터 9회까지 타수 기록을 두 개의 리스트로 받습니다."}, ["반복문"])
    partial = "1회부터 9회까지 진행되는 경기에서 현재까지 기록한 두 목록을 비교합니다."
    assert studio._analysis(sample | {"story": partial}, ["반복문"])


def test_note_duration_bound_constrains_each_measurement_and_allows_an_empty_input():
    sample = exercise("def longest(notes):", "    return max(notes) if notes else -1",
                      [([[5, 3]], 5), ([[]], -1), ([[2]], 2)])
    assert studio._analysis(sample | {"story": "입력 원소는 음표의 길이입니다. 각 길이는 1 이상의 정수입니다."}, ["반복문"])


def test_sorting_a_numeric_measurement_must_order_the_result_on_reversed_inputs():
    lines = exercise("def lengths(lines):", "    out = []\n    for line in lines:\n        out.append(len(line))\n    return out",
                     [([["hello", "hi"]], [5, 2]), ([["abc"]], [3]), ([[]], [])])
    with pytest.raises(RejectedExercise, match="title_operation"):
        studio._analysis(lines | {"title": "가사 길이 정렬하기"}, ["반복문"])
    assert studio._analysis(lines | {"title": "가사 줄마다 글자 수 구하기"}, ["반복문"])
    sorted_lines = {**lines, "solution": lines["solution"].replace("return out", "return sorted(out)"),
                    "tests": [lines["tests"][0].replace("[5, 2]", "[2, 5]"), *lines["tests"][1:]]}
    assert studio._analysis(sorted_lines | {"title": "가사 길이 정렬하기"}, ["반복문"])


def test_exercise_requiring_irrelevant_input_is_sent_back_for_repair():
    redundant = exercise("def next_song(current_song, queue):", "    return queue[0] if queue else '끝'",
                         [(["A", ["B"]], "B"), (["C", []], "끝"), (["D", ["E"]], "E")])
    with pytest.raises(RejectedExercise, match="unused_input"):
        studio._analysis(redundant, ["반복문"])


def test_counting_task_cannot_take_the_precomputed_answer_as_its_only_input():
    sample = exercise("def count_tracks(count):", "    total = count\n    return total",
                      [([0], 0), ([2], 2), ([5], 5)])
    with pytest.raises(RejectedExercise, match="title_operation"):
        studio._analysis(sample | {"title": "음반 트랙 수 계산"}, ["반복문"])
    actual = exercise("def count_tracks(tracks):", "    return len(tracks)",
                      [([[]], 0), ([['a']], 1), ([['a', 'b']], 2)])
    assert studio._analysis(actual | {"title": "음반 트랙 수 계산"}, ["반복문"])


def test_count_of_tracks_is_not_the_total_duration_of_tracks():
    sample = EXERCISE | {"title": "음반 트랙 수 계산기", "story": "각 트랙의 재생 시간 목록에서 총 재생 시간을 계산합니다."}
    with pytest.raises(RejectedExercise, match="title_operation"):
        studio._analysis(sample, ["반복문"])
    assert studio._analysis(sample | {"title":"음반 총 재생 시간 계산"}, ["반복문"])


def test_batting_average_uses_official_at_bats():
    sample = exercise("def avg(hits, at_bats):", "    return hits / at_bats if at_bats else 0",
                      [([1, 4], 0.25), ([0, 0], 0), ([2, 4], 0.5)]) | {"title": "야구 경기 타율 계산"}
    with pytest.raises(RejectedExercise, match="metric_role"):
        studio._analysis(sample | {"story": "안타 수를 타석 수로 나누어 타율을 계산합니다."}, ["반복문"])
    assert studio._analysis(sample | {"story": "타석에서 볼넷 등을 제외한 공식 타수로 안타 수를 나눕니다."}, ["반복문"])
    rounded = sample | {"story": "안타 수를 공식 타수로 나누어 소수점 둘째 자리까지 반올림하세요."}
    with pytest.raises(RejectedExercise, match="grading_example"):
        studio._analysis(rounded, ["반복문"])
    rounded["solution"] = sample["solution"].replace("hits / at_bats", "int(hits * 100 / at_bats + 0.5) / 100")
    rounded["tests"] = [*sample["tests"], "assert avg(1, 6) == 0.17"]
    assert studio._analysis(rounded, ["반복문"])


def test_batter_names_and_batting_result_codes_describe_different_inputs():
    sample = exercise("def first(events):", "    for i in range(len(events)):\n        if events[i] == 'home_run':\n            return i\n    return -1",
                      [([[]], -1), ([['home_run']], 0), ([['single', 'home_run']], 1)])
    with pytest.raises(RejectedExercise, match="metric_role"):
        studio._analysis(sample | {"story": "타자 이름이 담긴 리스트에서 첫 홈런의 위치를 찾으세요."}, ["반복문"])
    assert studio._analysis(sample | {"story": "타격 결과 목록에서 첫 홈런의 위치를 찾으세요."}, ["반복문"])


def test_winning_percentage_cannot_be_inferred_from_hits_and_at_bats():
    sample = exercise("def rate(hits, at_bats):", "    if at_bats == 0:\n        return 0\n    return hits / at_bats",
                      [([15, 0], 0), ([1, 4], 0.25), ([3, 3], 1.0)])
    with pytest.raises(RejectedExercise, match="metric_role"):
        studio._analysis(sample | {"title":"야구 타자 승률 계산기","story":"안타 수를 출루 수로 나눕니다."}, ["반복문"])
    with pytest.raises(RejectedExercise, match="physical_input"):
        studio._analysis(sample | {"title":"야구 타율 계산","story":"안타 수를 공식 타수로 나눕니다."}, ["반복문"])


def test_shared_bound_with_two_named_scores_is_checked_on_both_inputs():
    problem = exercise("def wins(home_score, away_score):", "    return home_score > away_score",
                       [([5, 3], True), ([0, 0], False), ([0, 99], False)])
    problem["story"] = "홈팀 점수와 원정팀 점수를 비교합니다. 두 점수는 모두 0 이상 99 이하의 정수입니다."
    assert studio._analysis(problem, ["반복문"])
    with pytest.raises(RejectedExercise, match="input_range"):
        studio._analysis(problem | {"tests": [*problem["tests"], "assert wins(0, 101) == False"]}, ["반복문"])


def test_scalar_initial_value_list_length_and_final_value_have_separate_ranges():
    problem = exercise("def volume(initial_volume, changes):", "    return max(0, min(100, initial_volume + sum(changes)))",
                       [([50, [-20]], 30), ([95, [20]], 100), ([0, []], 0)])
    problem["story"] = "최종 볼륨은 0 이상 100 이하입니다. 초기 볼륨은 0 이상 100 이하이며, 명령 목록의 길이는 0 이상 5개 이하입니다."
    assert studio._analysis(problem, ["반복문"])
    with pytest.raises(RejectedExercise, match="input_range"):
        studio._analysis(problem | {"tests": [*problem["tests"], "assert volume(0,[1,1,1,1,1,1]) == 6"]}, ["반복문"])


def test_each_new_project_finishes_with_the_department_task_it_advertises(monkeypatch):
    provider(monkeypatch, [EXERCISE, LONGEST])
    projects = asyncio.run(studio.generate_candidates("음악", "BEGINNER"))
    for project, problem, expected in zip(projects, [EXERCISE, LONGEST], (6, 4)):
        assert project["title"] == problem["title"]
        assert project["version"] == 3
        stages = project["steps"]
        assert len(stages) == 3
        assert len(stages[0]["cases"]) < len(stages[1]["cases"]) < len(stages[2]["cases"])
        assert len(stages[2]["cases"]) == len(problem["tests"])
        for i in range(3):
            check = studio.check_step(project, i, problem["solution"], [problem["solution"]] * i)
            assert check["passed"]
        assert check["output"] == expected == studio.public_project(project)["preview"]["output"]


def test_semantic_rejection_regenerates_only_the_failed_slot(monkeypatch, caplog):
    seen = []
    def review(body):
        reviewed = studio_review_result(body)
        seen.append(body["request_id"])
        if len(seen) == 4:
            reviewed["items"][2].update(earned=0, reason="이 값은 가상 관측 단위와 맞지 않습니다.")
            reviewed.update(score=100-reviewed["items"][2]["max"], verdict="오류")
        return reviewed

    requests = provider(monkeypatch, [EXERCISE, LONGEST, LONGEST], review)
    first, second = asyncio.run(studio.generate_candidates("음악", "BEGINNER"))
    assert "가상 관측 단위" in requests[-1]["repair_feedback"]
    assert seen[3] in caplog.text and "가상 관측 단위" not in caplog.text
    assert [p["generation"]["reviewId"] for p in (first, second)] == [seen[1], seen[5]]


def test_title_only_review_cannot_borrow_the_answer_from_the_description(monkeypatch):
    seen = []

    def review(body):
        seen.append(body)
        grade = studio_review_result(body)
        if body["run_result"]["type"] == "run" and "연주 순서 계산" in body["problem"]["story"]:
            assert "실제 비공개 지문" not in str(body)
            grade["items"][0].update(earned=0, reason="순서를 약속했지만 실제 결과는 시간의 합계입니다.")
            grade.update(score=0, verdict="오류")
        return grade

    off = EXERCISE | {"title": "연주 순서 계산", "story": "실제 비공개 지문. 곡 길이를 더하세요."}
    requests = provider(monkeypatch, [off, EXERCISE, LONGEST], review)
    first, second = asyncio.run(studio.generate_candidates("음악", "BEGINNER"))
    assert "순서를 약속" in requests[1]["repair_feedback"]
    assert seen[0]["run_result"]["type"] == "run"
    fn = EXERCISE["signature"].split("(")[0].split()[-1]
    assert f"{fn}([" in seen[0]["run_result"]["stdout"]
    assert "[[" not in seen[0]["run_result"]["stdout"]
    full = next(r for r in seen if r["request_id"] == first["generation"]["reviewId"])
    assert f"{fn}([" in full["problem"]["story"]
    assert seen[0]["request_id"] not in (first["generation"]["titleReviewId"], second["generation"]["titleReviewId"])
