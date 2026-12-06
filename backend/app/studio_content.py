"""Generate and run pinned three-stage projects around a department-authored function."""

import asyncio
import re
from time import monotonic

from .integrations import coursework_runner as runner
from .integrations.coursework_ai import (
    CONCEPTS, RUNNER_INSTRUCTIONS, CourseworkError, RejectedExercise, _prepare_exercise, configured_client,
)


STUDIO_INSTRUCTIONS = """관심사에 어울리는 구체적인 작품·활동을 소재로 제목과 상황을 창작하세요.
이 함수는 관심사 기록을 분석하는 프로젝트의 핵심입니다. 파라미터는 한 개, 입력은
0~1000 사이의 정수로 된 짧은 리스트, 출력은 정수 하나입니다. 값의 의미와 계산 규칙을 설명하세요.
예를 들어 재생 목록의 총 길이, 관측한 밝기 중 기준 이상의 개수처럼 주제와 계산을 연결하세요.
입력이 달라지면 결과도 달라져야 합니다. 빈 목록도 처리하세요. title, story, intent에는 해답 코드를 넣지 마세요."""


def _analysis(result, concept_list):
    exercise = _prepare_exercise(result, concept_list)
    problem = exercise["problem"]
    if any(len(problem[k]) > limit or re.search(r"```|\bdef\s+\w+\s*\(|\breturn\s+\S", problem[k])
           for k, limit in (("title", 120), ("story", 2000), ("intent", 1600))):
        raise RejectedExercise("제목·상황·풀이 목표를 한국어 문장으로 짧게 작성하고 풀이 코드는 solution에만 두세요.")
    fn = runner.function(exercise["solution"])
    cases = []
    deadline = monotonic() + 8
    for test in exercise["tests"]:
        _, args, expected = runner.test_case(test)
        if (len(args) == 1 and type(args[0]) is list and len(args[0]) <= 32
                and all(type(value) is int and 0 <= value <= 1000 for value in args[0])
                and type(expected) is int and abs(expected) <= 1_000_000
                and type(runner.evaluate_function(fn, args, deadline)) is int):
            cases.append({"args": args, "output": expected})
    if len(cases) < 3 or len({case["output"] for case in cases}) < 2:
        raise RejectedExercise("서로 다른 짧은 정수 리스트 하나를 받는 테스트 3개 이상을 작성하세요. "
                               "입력값은 0~1000, 출력은 정수 하나이고 서로 다른 출력이 두 종류 이상이어야 합니다.")
    cases.sort(key=lambda case: len(case["args"][0]), reverse=True)
    return {
        "title": problem["title"], "story": problem["story"], "intent": problem["intent"],
        "concept": problem["concept"], "starter": exercise["starter_code"], "functionName": fn.name, "cases": cases,
    }


async def generate_candidates(interest, level, weak_concepts=()):
    weak = list(weak_concepts or ())
    concepts = list(dict.fromkeys([*CONCEPTS, *weak]))
    client = configured_client()
    level_label = "중급" if level == "INTERMEDIATE" else "초급"
    base = f"학습자의 관심사: {interest}\n학습 수준: {level_label}\n{RUNNER_INSTRUCTIONS}\n{STUDIO_INSTRUCTIONS}"
    prompt = base
    for attempt in (1, 2):
        try:
            # This provider uses its intermediate format for a full Python function.
            result, meta = await client.request("generate", {
                "concept": "auto", "concept_list": concepts, "level": "중급", "interest": prompt,
                "recent_wrong_concepts": weak, "recent_practiced_concepts": [],
            })
            try:
                core = await asyncio.to_thread(_analysis, result, concepts)
            except (runner.UnsupportedProgram, SyntaxError, ArithmeticError, RecursionError, IndexError, TypeError, NameError):
                raise RejectedExercise("참조 함수와 예시 전체를 짧은 정수 리스트에 대해 실행할 수 있게 단순화하세요.") from None
            break
        except CourseworkError as error:
            if attempt == 2:
                raise
            reason = error.feedback if isinstance(error, RejectedExercise) else {
                "generate: unknown_concept": "선택한 concept은 concept_list의 항목 하나와 정확히 같아야 합니다.",
                "generate: invalid_json": "완전한 generate JSON 객체를 반환하세요.",
                "generate: invalid_response": "generate의 필수 필드와 자료형을 확인하세요.",
            }.get(str(error))
            if not reason:
                raise
            prompt = f"{base}\n이전 응답의 검증 실패 사유: {reason}"
    meta = {**meta, "attempts": attempt}
    return [_project(kind, core, interest, weak, meta) for kind in ("goal", "change")]


def _step(title, instructions, signature, cases):
    return {"title": title, "instructions": instructions, "starterCode": signature + "\n    pass",
            "functionName": signature.split("(", 1)[0][4:], "cases": cases}


def _case(args, output):
    return {"args": args, "output": output}


def _project(kind, core, interest, weak, meta):
    analysis = {"title": core["title"], "instructions": core["intent"], "starterCode": core["starter"],
                "functionName": core["functionName"], "cases": core["cases"]}
    cases = core["cases"]
    scenarios = []
    if kind == "goal":
        title = f'{core["title"]} · 목표 알림'
        goal = "빠진 기록을 정리하고 분석값이 목표에 도달했는지 알려주는 프로그램을 만드세요."
        first = _step("누락된 기록 정리", "누락 표시인 -999만 제거한 새 리스트를 반환하세요. 나머지 기록의 순서를 유지하세요.",
                      "def clean_records(records):", [
                          _case([[-999, 3, -999, 1]], [3, 1]), _case([[]], []), _case([[-999, -999]], []),
                          _case([[0, 4, 0]], [0, 4, 0])])
        last = _step("목표 도달 알림", "분석값 value가 목표 target 이상이면 '도달', 작으면 '미달'을 반환하세요.",
                     "def goal_status(value, target):", [
                         _case([6, 5], "도달"), _case([4, 5], "미달"), _case([0, 0], "도달"), _case([-2, -1], "미달")])
        for i, case in enumerate(cases):
            value = case["output"]
            target = value + (0, 1, -1)[i % 3]
            records = [-999, *case["args"][0], -999]
            first["cases"].append(_case([records], case["args"][0]))
            scenarios.append({"input": {"records": records, "target": target}, "output": "도달" if value >= target else "미달"})
    else:
        title = f'{core["title"]} · 두 기간 비교'
        goal = "두 기간의 최근 기록을 같은 방식으로 분석하고 결과가 얼마나 늘거나 줄었는지 계산하세요."
        first = _step("최근 기록 고르기", "records에서 마지막 limit개를 원래 순서로 반환하세요. limit는 0 이상의 정수이며, "
                      "0이면 빈 리스트, 기록 수보다 크면 전체를 반환합니다.", "def recent_records(records, limit):", [
                          _case([[5, 1, 2], 2], [1, 2]), _case([[1], 0], []), _case([[], 3], []), _case([[2, 6], 9], [2, 6])])
        last = _step("기간별 변화 계산", "현재 기간의 분석값 current에서 이전 기간의 분석값 previous를 뺀 정수를 반환하세요.",
                     "def measure_change(current, previous):", [
                         _case([9, 4], 5), _case([4, 9], -5), _case([1, 1], 0), _case([0, -2], 2)])
        limit = len(cases[0]["args"][0])
        for i, case in enumerate(cases):
            # Pair each period with a different result to make the preview meaningful.
            before = next(c for c in cases[i:] + cases[:i] if c["output"] != case["output"])
            periods = {}
            for period, sample in (("current", case), ("previous", before)):
                values = sample["args"][0]
                periods[period] = [31, *values] if len(values) == limit else list(values)
                window_case = _case([periods[period], limit], values)
                if window_case not in first["cases"]:
                    first["cases"].append(window_case)
            scenarios.append({"input": {**periods, "limit": limit}, "output": case["output"] - before["output"]})
    concept = core["concept"]
    ability = f"최근 복습 개념인 {concept}을 연습합니다." if concept in weak else f"{concept}을 활용합니다."
    return {"version": 1, "kind": kind, "title": title, "summary": f'{core["story"]} {goal}',
            "reason": f"관심사 ‘{interest}’에 맞춘 프로젝트로 {ability}", "steps": [first, analysis, last],
            "scenarios": scenarios, "generation": meta}


def public_project(snapshot):
    steps = []
    for step in snapshot["steps"]:
        public = {key: step[key] for key in ("title", "instructions", "starterCode")}
        public["examples"] = [{"input": c["args"], "output": c["output"]} for c in step["cases"][:2]]
        steps.append(public)
    return {key: snapshot[key] for key in ("title", "summary", "reason")} | {
        "preview": snapshot["scenarios"][0], "steps": steps}


def _composed(kind, functions, inputs, deadline):
    def run(index, *args):
        return runner.evaluate_function(functions[index], args, deadline)

    if kind == "goal":
        values = run(0, inputs["records"])
        return run(2, run(1, values), inputs["target"])
    values = [run(0, inputs[period], inputs["limit"]) for period in ("current", "previous")]
    return run(2, run(1, values[0]), run(1, values[1]))


def _matches(actual, expected):
    if type(actual) is not type(expected):
        return False
    if type(expected) is list:
        return len(actual) == len(expected) and all(_matches(a, b) for a, b in zip(actual, expected))
    return actual == expected


def check_step(snapshot, step_index, code, previous_codes):
    """Run the learner's functions; the final step must pass both unit and connected examples."""
    def failed(message):
        return {"passed": False, "feedback": message, "output": None}

    step = snapshot["steps"][step_index]
    deadline = monotonic() + 8
    try:
        fn = runner.function(code)
        if fn.name != step["functionName"] or len(fn.args.args) != len(step["cases"][0]["args"]):
            return failed("제시된 함수 이름과 매개변수 개수를 확인하세요.")
        for case in step["cases"]:
            value = runner.evaluate_function(fn, case["args"], deadline)
            if not _matches(value, case["output"]):
                return failed(f"입력 {case['args']!r}일 때 {case['output']!r}을 반환해야 합니다. 반환값을 확인하세요.")
        if step_index < len(snapshot["steps"]) - 1:
            return {"passed": True, "feedback": "단계 테스트를 모두 통과했습니다.", "output": None}
        if len(previous_codes) != step_index:
            return failed("이전 단계의 풀이를 확인하세요.")
        functions = [runner.function(source) for source in previous_codes] + [fn]
        for i, scenario in enumerate(snapshot["scenarios"]):
            output = _composed(snapshot["kind"], functions, scenario["input"], deadline)
            if not _matches(output, scenario["output"]):
                return failed("함수를 연결한 결과가 예상 출력과 다릅니다. 각 단계의 입력과 반환값을 확인하세요.")
            if i == 0:
                preview_output = output
        return {"passed": True, "feedback": "세 함수를 연결해 전체 예시를 모두 통과했습니다.", "output": preview_output}
    except (runner.UnsupportedProgram, SyntaxError, ArithmeticError, IndexError, TypeError, ValueError, NameError, RecursionError):
        return failed("함수를 실행할 수 없습니다. 파이썬 문법, 입력 범위와 지원되는 연산을 확인하세요.")
