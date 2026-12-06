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
