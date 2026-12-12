"""Additional verified exercises for Studio when prepared cards repeat."""

from dataclasses import dataclass
from functools import cache

from .integrations.coursework_runner import function
from .interest_projects import LESSONS, _theme
from .studio_content import _learning_project
from .studio_pool_fallback import _snapshot


@dataclass(frozen=True)
class Exercise:
    scenario: int
    title: str
    concept: str
    task: str
    hint: str
    solution: str
    examples: tuple


EXERCISES = (
    Exercise(
        0, "누적 기록 그래프 만들기", "누적 계산",
        "목록 values를 순서대로 더하면서 각 시점까지의 합계를 목록으로 반환하세요.",
        "값을 더할 때마다 바뀐 합계를 새 목록 끝에 추가하세요.",
        "def running_totals(values):\n"
        "    result = []\n    total = 0\n    for value in values:\n"
        "        total += value\n        result.append(total)\n    return result",
        (([[]], []), ([[3]], [3]), ([[2, 0, 4]], [2, 2, 6]), ([[1, 3, 1, 2]], [1, 4, 5, 7])),
    ),
    Exercise(
        0, "직전 기록을 넘어선 횟수 세기", "인덱싱",
        "목록 values에서 바로 앞 값보다 큰 값이 몇 번 나오는지 반환하세요. 첫 값은 비교에서 제외하세요.",
        "두 번째 값부터 왼쪽 이웃과 비교하세요. 같은 값은 세지 않습니다.",
        "def count_rises(values):\n"
        "    count = 0\n    for i in range(1, len(values)):\n"
        "        if values[i] > values[i - 1]:\n            count += 1\n    return count",
        (([[]], 0), ([[5]], 0), ([[1, 2, 2, 4]], 2), ([[4, 2, 3]], 1)),
    ),
    Exercise(
        0, "두 기록이 비긴 시점 찾기", "조건 분기",
        "길이가 같은 두 목록 first와 second에서 같은 위치의 값이 일치하는 번호를 순서대로 반환하세요. "
        "번호는 1부터 시작하며 일치하는 값이 없으면 빈 목록을 반환하세요.",
        "두 목록에 같은 인덱스를 사용하세요.",
        "def ties(first, second):\n"
        "    result = []\n    for i in range(len(first)):\n"
        "        if first[i] == second[i]:\n            result.append(i + 1)\n    return result",
        (([[], []], []), ([[2], [1]], []), ([[2, 0, 3], [2, 1, 3]], [1, 3]), ([[1, 2], [0, 2]], [2])),
    ),
    Exercise(
        0, "목표를 처음 달성한 시점 찾기", "반복문",
        "목록 values를 차례로 더해 누적값이 양의 정수 goal 이상이 되는 첫 번째 번호를 반환하세요. "
        "번호는 1부터 시작하며 목표에 도달하지 못하면 0을 반환하세요.",
        "합계가 목표에 도달하는 순간 반복을 끝내세요.",
        "def reach_goal(values, goal):\n"
        "    total = 0\n    for i in range(len(values)):\n        total += values[i]\n"
        "        if total >= goal:\n            return i + 1\n    return 0",
        (([[], 3], 0), ([[4], 3], 1), ([[2, 0, 3, 1], 5], 3), ([[2, 1], 4], 0)),
    ),
    Exercise(
        1, "상위 세 기록 추리기", "정렬",
        "목록 values에서 큰 값부터 최대 세 개를 골라 내림차순 목록으로 반환하세요. 동점도 각각 포함하세요.",
        "오름차순으로 정렬하고 뒤에서부터 최대 세 개를 읽으세요.",
        "def top_three(values):\n"
        "    ordered = sorted(values)\n    result = []\n    for i in range(min(3, len(ordered))):\n"
        "        result.append(ordered[len(ordered) - 1 - i])\n    return result",
        (([[]], []), ([[4]], [4]), ([[2, 5]], [5, 2]), ([[4, 7, 2, 7, 5]], [7, 7, 5])),
    ),
    Exercise(
        1, "최고와 최저 기록의 차이 구하기", "최댓값과 최솟값",
        "목록 values의 최댓값에서 최솟값을 뺀 값을 반환하세요. 빈 목록이면 0을 반환하세요.",
        "목록이 비어 있는지 먼저 확인하세요.",
        "def spread(values):\n    if not values:\n        return 0\n    return max(values) - min(values)",
        (([[]], 0), ([[4]], 0), ([[6, 2, 9, 4]], 7), ([[3, 3, 3]], 0)),
    ),
    Exercise(
        1, "기준을 연속으로 넘긴 최장 구간 구하기", "연속 구간",
        "목록 values에서 limit보다 큰 값이 연속으로 나타나는 가장 긴 구간의 길이를 반환하세요. "
        "그런 값이 없으면 0을 반환하세요.",
        "기준 이하의 값이 나오면 현재 길이만 0으로 되돌리세요.",
        "def longest_streak(values, limit):\n"
        "    best = 0\n    length = 0\n    for value in values:\n        if value > limit:\n"
        "            length += 1\n            best = max(best, length)\n        else:\n"
        "            length = 0\n    return best",
        (([[], 2], 0), ([[2, 1], 2], 0), ([[3, 4, 2, 5], 2], 2), ([[1, 0, 2, 1, 4], 0], 3)),
    ),
    Exercise(
        2, "한도 초과분만 합산하기", "누적 계산",
        "목록 values의 각 항목에 개별 한도 limit을 적용합니다. 한도를 넘긴 항목마다 초과한 양만 더해 반환하세요.",
        "한도와 같은 값의 초과분은 0입니다.",
        "def excess(values, limit):\n"
        "    total = 0\n    for value in values:\n        total += max(0, value - limit)\n    return total",
        (([[], 2], 0), ([[3], 3], 0), ([[6, 2, 5], 3], 5), ([[1, 8, 4], 4], 4)),
    ),
    Exercise(
        2, "여유가 적은 순서대로 정리하기", "정렬",
        "목록 costs에서 한도 budget 이하인 값만 골라 큰 값부터 정렬해 반환하세요. "
        "각 항목은 독립적으로 판단하며 같은 값도 모두 포함하세요.",
        "한도에 가장 가까운 값이 첫 번째입니다.",
        "def closest_fits(costs, budget):\n"
        "    ordered = sorted(costs)\n    result = []\n    for i in range(len(ordered)):\n"
        "        value = ordered[len(ordered) - 1 - i]\n        if value <= budget:\n"
        "            result.append(value)\n    return result",
        (([[], 4], []), ([[6], 3], []), ([[2, 5, 4, 2], 4], [4, 2, 2]), ([[1, 3], 5], [3, 1])),
    ),
    Exercise(
        2, "연속한 두 항목의 최소 소요량 구하기", "인덱싱",
        "목록 costs에서 이웃한 두 값을 더했을 때 가장 작은 합을 반환하세요. 항목이 두 개 미만이면 0을 반환하세요.",
        "첫 두 항목의 합으로 시작하고 한 칸씩 옮겨 가며 비교하세요.",
        "def cheapest_pair(costs):\n"
        "    if len(costs) < 2:\n        return 0\n    best = costs[0] + costs[1]\n"
        "    for i in range(2, len(costs)):\n        best = min(best, costs[i - 1] + costs[i])\n    return best",
        (([[]], 0), ([[3]], 0), ([[1, 7, 3, 2]], 5), ([[3, 4]], 7), ([[2, 1, 6]], 3)),
    ),
)


@cache
def local_references():
    """Resolve the fixed exercises in old snapshots without persisting solutions."""
    sources = [lesson.scaffold.replace("___", lesson.missing) for group in LESSONS for lesson in group]
    sources.extend(exercise.solution for exercise in EXERCISES)
    return {fn.name: fn for fn in map(function, sources)}


def alternatives(topic, level):
    """Render each distinct local exercise for the requested card's topic."""
    _, scenarios = _theme(topic)
    for scenario, lessons in zip(scenarios, LESSONS):
        for lesson in lessons:
            if lesson.id != "fits":
                yield _snapshot(topic, level, scenario, lesson)

    for exercise in EXERCISES:
        scenario = scenarios[exercise.scenario]
        signature = exercise.solution.splitlines()[0]
        instruction = f"입력 자료는 {scenario.measure} 기록입니다. {exercise.task}"
        if level == "BEGINNER":
            instruction += f"\n힌트 · {exercise.hint}"
        core = {
            "title": f"{scenario.title} · {exercise.title}",
            "story": f"‘{topic}’ 프로젝트. {scenario.measure} 기록을 분석합니다. {exercise.task}",
            "intent": instruction,
            "concept": exercise.concept,
            "starter": signature + "\n    pass",
            "functionName": signature[4:signature.index("(")],
            "cases": [{"args": args, "output": output} for args, output in exercise.examples],
        }
        project = _learning_project(core, topic, (), {"source": "verified-interest-exercises"})
        project["reason"] = f"검증된 연습 문제입니다. {project['reason']}"
        yield project
