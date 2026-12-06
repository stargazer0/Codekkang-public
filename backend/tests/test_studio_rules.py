import pytest

from backend.app import studio_content as studio
from backend.app.integrations.coursework_runner import function


@pytest.mark.parametrize(("source", "details"), [
    ("""def select_volumes(values, threshold):
    selected = []
    for value in values:
        if value >= threshold:
            selected.append(value * 2)
    return selected""", ("각 기록 ≥ threshold", "각 기록 × 2", "순서", "리스트")),
    ("def ranking(scores):\n    return sorted(scores)", ("오름차순",)),
    ("""def label(score, limit):
    if score > limit:
        return '통과'
    return '대기'""", ("score > limit", "통과", "대기")),
])
def test_shows_condition_and_operation_from_valid_reference(source, details):
    rule = studio._calculation_rule(function(source))
    assert rule and all(detail in rule for detail in details)


def test_unrecognized_running_record_has_no_inferred_rule():
    fn = function("""def previous_peaks(values):
    highest = 0
    peaks = []
    for value in values:
        if value > highest:
            highest = value
            peaks.append(value)
    return peaks""")
    assert studio._calculation_rule(fn) is None
