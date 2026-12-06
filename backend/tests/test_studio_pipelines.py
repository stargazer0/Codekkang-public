import json

import pytest

from backend.tests.studio_v2_fixture import pinned_project

from backend.app import studio_content as studio, studio_store
from backend.app.integrations.coursework_ai import RejectedExercise
from backend.tests.test_studio_content import EXERCISE


def exercise(signature, body, cases):
    name = signature.split("(")[0].split()[1]
    return {
        **EXERCISE, "title": name, "story": "입력 기록을 처리합니다.", "intent": "예시의 입력과 출력에 맞춰 함수를 완성하세요.",
        "signature": signature, "solution": signature + "\n" + body, "blank_line": 2,
        "tests": [f"assert {name}({', '.join(map(repr, args))}) == {expected!r}" for args, expected in cases],
    }


SORTED = exercise("def order_tracks(tracks):", "    return sorted(tracks)", [
    ([["c", "a", "b", "e", "d"]], ["a", "b", "c", "d", "e"]), ([["b"]], ["b"]), ([[]], []),
])
COMPARE = exercise("def louder(left, right):", "    return left > right", [
    ([5, 2], True), ([8, 8], False), ([1, 4], False),
])
FILTER = exercise("def visible_stars(magnitudes):",
                  "    visible = []\n    for m in magnitudes:\n        if m <= 5:\n            visible.append(m)\n    return visible",
                  [([[7, 4, 0, 6, 5]], [4, 0, 5]), ([[]], []), ([[9]], [])])
TRANSFORM = exercise("def double_volumes(volumes):",
                     "    result = []\n    for v in volumes:\n        result.append(v * 2)\n    return result",
                     [([[2, 4]], [4, 8]), ([[0]], [0]), ([[]], [])])
PREVIEW = ("def preview_items(items, limit):\n    shown = []\n    for item in items:\n"
           "        if len(shown) < limit:\n            shown.append(item)\n    return shown")
REMAINING = "def remaining_items(total, shown):\n    return total - shown"
CHANGED = "def result_changed(previous, current):\n    return previous != current"
STATUS = 'def update_status(changed):\n    return "갱신" if changed else "유지"'


@pytest.mark.parametrize(("interest", "problem", "kind", "codes", "want"), [
    ("음악", SORTED, "goal", [SORTED["solution"], PREVIEW, REMAINING], {"미리보기": ["a", "b", "c"], "남은 항목": 2}),
    ("음악", COMPARE, "change", [COMPARE["solution"], CHANGED, STATUS], "갱신"),
    ("천문", FILTER, "change", [FILTER["solution"], PREVIEW, REMAINING], {"미리보기": [4, 0, 5], "남은 항목": 0}),
    ("음악", TRANSFORM, "goal", [TRANSFORM["solution"], PREVIEW, REMAINING], {"미리보기": [4, 8], "남은 항목": 0}),
])
def test_new_result_types_run_all_three_steps_from_persisted_examples(interest, problem, kind, codes, want):
    core = studio._analysis(problem, ["반복문"])
    frozen = pinned_project(kind, core, interest, [], {})
    snapshot = json.loads(json.dumps(frozen))
    for index, step in enumerate(snapshot["steps"]):
        name, cases = studio_store._decode_cases(json.dumps(studio_store.step_assertions(step)))
        assert (name, cases) == (step["functionName"], step["cases"])
        result = studio.check_step(snapshot, index, codes[index], codes[:index])
        assert result["passed"], result
    assert result["output"] == want == studio.public_project(snapshot)["preview"]["output"]


@pytest.mark.parametrize("problem", [
    exercise("def f(x):", "    return x > 0", [([1], 1), ([0], 0), ([-1], 0)]),
    exercise("def f(x):", "    return tuple(x)", [([[1]], (1,)), ([[]], ()), ([[2, 0]], (2, 0))]),
])
def test_only_exact_json_compatible_results_can_be_published(problem):
    with pytest.raises(RejectedExercise):
        studio._analysis(problem, ["반복문"])
