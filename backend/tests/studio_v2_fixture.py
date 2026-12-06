"""Original v2 authoring rules retained for migration and learner replay fixtures."""

from backend.app.integrations import coursework_runner as runner
from backend.app.studio_store import step_assertions


def _step(title, instructions, signature, cases):
    return {"title": title, "instructions": instructions, "starterCode": signature + "\n    pass",
            "functionName": signature.split("(", 1)[0][4:], "cases": cases}


def _case(args, output):
    return {"args": args, "output": output}


def _result_preview(cases):
    preview = _step("결과 미리보기", "items의 앞에서 최대 limit개를 원래 순서로 담은 리스트를 반환하세요. "
                    "limit는 0 이상입니다.", "def preview_items(items, limit):",
                    [_case([[2, 5], 0], []), _case([[3], 2], [3])])
    remaining = _step("남은 항목 표시", "전체 항목 수 total에서 미리보기에 표시한 개수 shown을 빼서 반환하세요.",
                      "def remaining_items(total, shown):", [_case([7, 3], 4), _case([0, 0], 0)])
    scenarios = []
    for case in cases:
        items = case["output"]
        shown = items[:3]
        rest = len(items) - len(shown)
        preview["cases"].append(_case([items, 3], shown))
        remaining["cases"].append(_case([len(items), len(shown)], rest))
        scenarios.append({"input": {"args": case["args"], "limit": 3},
                          "output": {"미리보기": shown, "남은 항목": rest}})
    return preview, remaining, scenarios


def _change_notification(cases):
    changed = _step("두 결과 비교", "previous와 current의 값이 다르면 True, 같으면 False를 반환하세요.",
                    "def result_changed(previous, current):", [])
    status = _step("변경 알림", "changed가 True면 '갱신', False면 '유지'를 반환하세요.",
                   "def update_status(changed):", [_case([True], "갱신"), _case([False], "유지")])
    baseline = cases[0]
    scenarios = []
    # Show an actual change first and exercise both outcomes in the connected program.
    for case in sorted(cases, key=lambda c: c["output"] == baseline["output"]):
        different = baseline["output"] != case["output"]
        changed["cases"].append(_case([baseline["output"], case["output"]], different))
        scenarios.append({"input": {"previous": baseline["args"], "current": case["args"]},
                          "output": "갱신" if different else "유지"})
    return changed, status, scenarios


def _record_pipeline(kind, analysis):
    cases = sorted(analysis["cases"], key=lambda c: len(c["args"][0]), reverse=True)
    analysis = {**analysis, "cases": cases}
    scenarios = []
    if kind == "goal":
        suffix = "목표 알림"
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
        suffix = "두 기간 비교"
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
    return suffix, goal, [first, analysis, last], scenarios


def pinned_project(kind, core, interest, weak, meta):
    cases = core["cases"]
    analysis = {"title": core["title"], "instructions": core["intent"], "starterCode": core["starter"],
                "functionName": core["functionName"], "cases": cases}
    record_analysis = all(len(c["args"]) == 1 and type(c["args"][0]) is list and len(c["args"][0]) <= 32
                          and all(type(v) is int and 0 <= v <= 1000 for v in c["args"][0])
                          and type(c["output"]) is int and abs(c["output"]) <= 1_000_000 for c in cases)
    if record_analysis:
        suffix, goal, steps, scenarios = _record_pipeline(kind, analysis)
    elif all(type(c["output"]) is list for c in cases):
        kind, suffix = "preview", "결과 미리보기"
        goal = "결과의 첫 세 항목과 남은 개수를 보여주는 미리보기를 만드세요."
        preview, remaining, scenarios = _result_preview(sorted(cases, key=lambda c: len(c["output"]), reverse=True))
        steps = [analysis, preview, remaining]
    else:
        kind, suffix = "notification", "변경 알림"
        goal = "두 입력의 처리 결과를 비교해 갱신이 필요할 때 알려주는 프로그램을 만드세요."
        changed, status, scenarios = _change_notification(cases)
        steps = [analysis, changed, status]
    # The v1.2 store persists executable assertions. Validate their expanded size
    # here as combining valid individual examples can exceed the per-test limit.
    for step in steps:
        for statement in step_assertions(step):
            runner.test_case(statement)
    concept = core["concept"]
    ability = f"최근 복습 개념인 {concept}을 연습합니다." if concept in weak else f"{concept}을 활용합니다."
    return {"version": 2, "kind": kind, "title": f'{core["title"]} · {suffix}', "summary": f'{core["story"]} {goal}',
            "reason": f"관심사 ‘{interest}’에 맞춘 프로젝트로 {ability}", "steps": steps,
            "scenarios": scenarios, "generation": meta}
