import pytest

from backend.app import studio_content
from backend.app.integrations.coursework_ai import RejectedExercise
from backend.tests.test_studio_pipelines import exercise


def analyze(ex, description):
    return studio_content._analysis({**ex, "story": description}, ["반복문"])


LIGHT = exercise("def light(values):", "    for v in values:\n        if v > 0:\n            return v\n    return -1",
                 [([[0, 50]], 50), ([[0, 0, 1]], 1), ([[0, 1, 0, 200]], 1), ([[]], -1)])
MAXIMUM = exercise("def volume(values):", "    return max(values) if values else 0",
                   [([[2]], 2), ([[-2, -1]], -1), ([[]], 0)])
COMMON = exercise(
    "def common(team_a, team_b):",
    "    result = []\n    for p in team_a:\n        if p in team_b and p not in result:\n            result.append(p)\n    return result",
    [([["Kim", "Lee"], ["Lee", "Park"]], ["Lee"]), ([[], []], []),
     ([["Kim", "Lee"], ["Lee", "Kim"]], ["Kim", "Lee"])])


@pytest.mark.parametrize("statement", ["각 조명은 밝기 값(0~100)을 가집니다.", "밝기는 0 이상 100 이하인 정수입니다."])
def test_rejects_test_input_outside_advertised_range(statement):
    with pytest.raises(RejectedExercise, match="input_range"):
        analyze(LIGHT, statement)


def test_does_not_apply_list_length_range_to_element_values():
    analyze(LIGHT, "목록의 길이는 0~4입니다.")


@pytest.mark.parametrize("description", [
    "음악 오디션에서 참가자들이 5번의 실력을 평가받는다. 참가자의 점수 목록이 주어졌을 때, 모든 점수가 60점 이상인지 확인한다.",
    "5개의 점수를 입력받습니다.",
    "입력 목록의 길이는 정확히 5입니다.",
    "입력 목록의 길이는 5이며 최댓값을 반환합니다.",
])
def test_declared_fixed_input_cardinality_matches_every_graded_case(description):
    with pytest.raises(RejectedExercise, match="input_length"):
        analyze(MAXIMUM, description)


def test_fixed_count_includes_new_edge_cases_and_ignores_thresholds_or_background_counts():
    three = exercise("def score(xs):", "    return max(xs) if xs else 0",
                     [([[1, 2, 3]], 3), ([[9, 0, 4]], 9), ([[5, 2, 1]], 5)])
    analyze(three, "3개의 점수를 입력받습니다.")
    with pytest.raises(RejectedExercise, match="input_length"):
        analyze(three, "3개의 점수를 입력받습니다. 빈 목록이면 0을 반환하세요.")
    analyze(MAXIMUM, "참가자들이 5번의 실력을 평가받는다. 입력은 전체 공연의 볼륨 목록이다.")
    analyze(MAXIMUM, "60점 이상인 경우 통과합니다. 최대 5개의 점수를 입력받습니다.")
    analyze(MAXIMUM, "예를 들어 5개의 점수를 입력하면 가장 높은 값을 반환합니다.")
    analyze(MAXIMUM, "공연장 통로의 길이는 5입니다. 트랙의 볼륨 목록을 입력받습니다.")
    analyze(MAXIMUM, "목록의 길이가 5인 경우에만 알림을 보냅니다.")
    analyze(MAXIMUM, "출력 목록의 길이는 5이며 첫 번째와 마지막 값을 반환합니다.")


def test_raw_inning_run_counts_are_nonnegative_but_differences_and_general_scores_can_be_signed():
    runs = exercise("def calculate_total_score(innings_scores):", "    return sum(innings_scores)",
                    [([[1, 0]], 1), ([[0]], 0), ([[-1]], -1)])
    with pytest.raises(RejectedExercise, match="input_range"):
        analyze(runs, "야구 경기 중 매 이닝마다 득점 수를 알려주는 상황을 상상해 보자. 처음에는 점수가 0점이다. "
                "매 이닝마다 득점 수를 더해서 최종 점수를 계산해야 한다. 주어진 이닝별 득점 목록을 받아 "
                "최종 점수를 반환하는 함수를 작성해 보자.")
    analyze(MAXIMUM, "각 이닝에서 상대 팀과의 점수 차를 기록한 목록을 받습니다.")
    analyze(MAXIMUM, "이닝별 득점 목록에는 득점 조정 및 감점도 포함됩니다.")
    analyze(MAXIMUM, "각 선수의 평가 점수 목록이 주어집니다.")
    analyze(MAXIMUM, "팀별 득실 차가 입력으로 주어집니다. 이닝별 득점 목록을 반환하세요.")


def test_shows_actual_empty_result_and_rejects_conflicting_empty_contract():
    core = analyze(MAXIMUM, "주어진 볼륨 목록에서 가장 큰 값을 찾으세요.")
    assert "빈 목록" in core["intent"] and "0" in core["intent"].split("빈 목록")[-1]
    with pytest.raises(RejectedExercise, match="empty_list"):
        analyze(MAXIMUM, "빈 목록이면 -1을 반환합니다.")


def test_records_distinguishing_examples_and_explains_intersection_semantics():
    core = analyze(COMMON, "두 리스트에 모두 포함된 공통 타자 이름들을 찾아 리스트로 돌려주세요.")
    assert "team_a" in core["intent"] and "순서" in core["intent"] and "한 번" in core["intent"]
    assert any(len(set(case["args"][0])) != len(case["args"][0]) and case["output"]
               for case in core["cases"])


@pytest.mark.parametrize("claim", ["중복을 유지합니다.", "team_b의 순서를 유지합니다.", "오름차순으로 반환합니다."])
def test_rejects_conflicting_intersection_policy(claim):
    with pytest.raises(RejectedExercise, match="list_policy"):
        analyze(COMMON, "두 팀의 공통 타자를 찾으세요. " + claim)


def test_probes_explicit_empty_requirement_when_ai_omitted_the_test():
    sample = {**MAXIMUM, "tests": ["assert volume([3]) == 3", "assert volume([5]) == 5",
                                   "assert volume([-2]) == -2"]}
    with pytest.raises(RejectedExercise, match="empty_list"):
        analyze(sample, "리스트가 비어 있으면 -1을 반환합니다.")
    accepted = analyze(sample, "빈 입력 리스트이면 0을 반환합니다.")
    assert {"args": [[]], "output": 0} in accepted["cases"]


def test_range_is_scoped_to_specific_parameter_and_checks_one_sided_bounds():
    sample = exercise("def score(points, bonus):", "    return sum(points) + bonus",
                      [([[1, 2], -5], -2), ([[0], 9], 9), ([[3], 7], 10)])
    analyze(sample, "points의 원소는 0 이상입니다. bonus는 -10 이상입니다.")
    with pytest.raises(RejectedExercise, match="input_range"):
        analyze(sample, "bonus는 0 이상인 정수입니다.")
    analyze(LIGHT, "밝기가 1 이상인 값만 선택하세요.")


def test_empty_check_handles_independent_and_combined_lists():
    sample = exercise("def count(left, right):", "    return len(left) + len(right)",
                      [([[3], [1]], 2), ([[], [4]], 1), ([[1, 2], [3]], 3)])
    accepted = analyze(sample, "두 리스트가 모두 비어 있으면 0을 반환합니다.")
    assert {"args": [[], []], "output": 0} in accepted["cases"]
    with pytest.raises(RejectedExercise, match="empty_list"):
        analyze(sample, "두 리스트 중 하나라도 비어 있으면 0을 반환합니다.")


def test_sort_explains_duplicates_even_when_ai_fixtures_lack_them():
    sample = exercise("def rank(xs):", "    return sorted(xs)", [([[3, 2]], [2, 3]), ([[1]], [1]), ([[]], [])])
    core = analyze(sample, "순위를 계산하세요.")
    assert "중복" in core["intent"] and "오름차순" in core["intent"]
    assert any(len(set(c["output"])) < len(c["output"]) for c in core["cases"])


def test_distingishes_sorted_input_from_output_and_validates_input_uniqueness():
    sample = exercise("def negate(xs):", "    out = []\n    for x in xs:\n        out.append(0 - x)\n    return out",
                      [([[1, 2, 3]], [-1, -2, -3]), ([[1, 1]], [-1, -1]), ([[]], [])])
    analyze(sample, "입력 목록은 오름차순으로 주어집니다.")
    with pytest.raises(RejectedExercise, match="list_policy"):
        analyze(sample, "입력 목록은 중복 없이 주어집니다.")


DEDUP = exercise("def dedup(xs):",
                 "    out = []\n    for x in xs:\n        if x not in out:\n            out.append(x)\n    return out",
                 [([[3, 1, 3]], [3, 1]), ([[1, 1]], [1]), ([[]], [])])


@pytest.mark.parametrize("description", [
    "주어진 목록에서 중복을 제거한다.",
    "입력받은 리스트에서 중복된 항목을 제외하세요.",
    "입력된 배열에서 중복 값을 제거하고 원래 순서를 유지합니다.",
    "같은 값이 섞일 수 있습니다. 반환하는 목록은 중복 없이 처음 나온 순서를 따릅니다.",
])
def test_deduplication_allows_repeated_input_values(description):
    analyze(DEDUP, description)


@pytest.mark.parametrize("description", [
    "입력 목록은 중복 없이 주어집니다.",
    "중복을 제거한 목록이 입력됩니다.",
    "오름차순으로 주어진 목록에서 중복을 제거합니다.",
    "주어진 목록에서 중복을 제외하고 오름차순으로 정렬합니다.",
])
def test_deduplication_still_checks_explicit_input_and_order_claims(description):
    with pytest.raises(RejectedExercise, match="list_policy"):
        analyze(DEDUP, description)


def test_deduplication_rejects_repeated_output_even_for_unique_inputs():
    repeated = exercise("def echo(xs):", "    return xs + xs",
                        [([[2, 1]], [2, 1, 2, 1]), ([[3]], [3, 3]), ([[]], [])])
    with pytest.raises(RejectedExercise, match="list_policy"):
        analyze(repeated, "주어진 목록에서 중복을 제거합니다.")


def test_deduplication_checks_output_order_independently_of_input_order():
    reordered = exercise("def rank(xs):",
                         "    out = []\n    for x in xs:\n        if x not in out:\n            out.append(x)\n    return sorted(out)",
                         [([[3, 3, 1]], [1, 3]), ([[1, 1]], [1]), ([[]], [])])
    analyze(reordered, "주어진 목록에서 중복을 제외하고 오름차순으로 정렬합니다.")
    with pytest.raises(RejectedExercise, match="list_policy"):
        analyze(reordered, "주어진 목록에서 중복을 제거하고 원래 순서를 유지합니다.")


def test_rejects_preserve_order_instructions_for_output_that_reorders_the_input():
    sample = exercise("def rank(xs):", "    return sorted(xs)", [([[3, 2]], [2, 3]), ([[1]], [1]), ([[]], [])])
    with pytest.raises(RejectedExercise, match="list_policy"):
        analyze(sample, "입력 목록의 순서를 유지하여 반환하세요.")


@pytest.mark.parametrize(("field", "value", "reason"), [
    ("title", "가" * 121, "description_length"), ("story", "풀이: def task(items):", "description_code")])
def test_prose_rejections_identify_field_without_echoing_the_value(field, value, reason):
    with pytest.raises(RejectedExercise, match=reason) as error:
        studio_content._analysis({**MAXIMUM, field: value}, ["반복문"])
    assert field in error.value.feedback and value not in error.value.feedback


def test_handles_korean_ordinal_copula_and_filter_phrasing():
    with pytest.raises(RejectedExercise, match="list_policy"):
        analyze(COMMON, "두 목록의 교집합을 두 번째 목록 순서대로 반환합니다.")
    with pytest.raises(RejectedExercise, match="empty_list"):
        analyze(MAXIMUM, "리스트가 비어 있으면 결과는 -1입니다.")
    count = exercise("def count(xs):", "    total=0\n    for x in xs:\n        if x >= 3:\n            total+=1\n    return total",
                     [([[0, 1]], 0), ([[3]], 1), ([[3, 5]], 2)])
    analyze(count, "야구 경기에서 3 이상인 선수의 수를 반환하세요.")
