"""Opt-in sandbox smoke test with no AI requests or learner writes."""

import json

from backend.app import studio_content as studio, studio_store
from backend.app.integrations import coursework_cpython as cpython


SOURCE = """from collections import Counter
def tally(tracks):
    counts = Counter()
    i = 0
    while i < len(tracks):
        counts[tracks[i].lower()] += 1
        i += 1
    return {f'{name}': n for name, n in counts.items()}"""
TASK = {
    "title": "곡별 재생 횟수", "concept": "반복문", "concepts": ["반복문"],
    "story": "곡 이름을 소문자로 바꿔 곡별 재생 횟수를 딕셔너리로 반환합니다.",
    "intent": "while문을 사용해 재생 횟수를 세세요.", "blank_line": 3,
    "signature": "def tally(tracks):", "solution": SOURCE,
    "tests": ["assert tally([]) == {}", "assert tally(['B']) == {'b': 1}",
              "assert tally(['A', 'a', 'B']) == {'a': 2, 'b': 1}"],
}


def verify():
    assert cpython.enabled()
    project, _ = studio._build_candidate(TASK, ["반복문"], "음악", [], {}, [])
    project = json.loads(json.dumps(project))
    assert project["runner_version"] == cpython.VERSION
    assert "Counter" not in str(project)
    for index, step in enumerate(project["steps"]):
        restored = studio_store._decode_cases(json.dumps(studio_store.step_assertions(step)), cpython.VERSION)
        assert restored == ("tally", step["cases"])
        verdict = studio.check_step(project, index, SOURCE, [SOURCE] * index)
        assert verdict["passed"], verdict["feedback"]
    assert verdict["output"] == {"a": 2, "b": 1}
    wrong = "def tally(tracks):\n    return {t.lower(): True for t in tracks}"
    assert not studio.check_step(project, 1, wrong, [SOURCE])["passed"]
    print("CPython: reference, storage, three steps, preview and typed rejection passed")


if __name__ == "__main__":
    verify()
