"""Generate and run pinned three-stage projects around a department-authored function."""

import ast
import asyncio
from dataclasses import dataclass, field
import json
import logging
import re
from random import choice
from time import monotonic
from uuid import uuid4

from .integrations import coursework_runner as runner
from .studio_rules import grading_rules
from .studio_store import step_assertions
from .integrations.coursework_ai import (
    CONCEPTS, CourseworkError, RejectedExercise, RejectedRunnerSyntax, _prepare_exercise, configured_client,
)


GENERATION_TIMEOUT_SECONDS = 270
MAX_CANDIDATE_ATTEMPTS = 5
log = logging.getLogger("uvicorn.error")

GENERATION_CORRECTIONS = {
    "generate: unknown_concept": "concept_list에 있는 개념 하나를 골라 concept에 정확하게 쓰세요.",
    "generate: concept_mismatch": "요청이 지정한 concept를 그대로 사용하세요.",
    "generate: invalid_json": "generate 응답 전체를 완전한 JSON 객체 하나로 작성하세요.",
    "generate: invalid_response": "generate 응답의 필수 필드와 자료형을 검토해 다시 출제하세요.",
}
TRANSIENT_GENERATION_ERRORS = {"generate: " + code for code in (
    "gpu_busy", "timeout", "network_error", "http_429", "http_500", "http_502", "http_503", "http_504")}
RUNNER_SYNTAX_GUIDE = (
    "실행기 문법: 단일 def 안에서 변수 하나씩 대입, 산술·비교·인덱싱, if/else, for(변수 한 개), return을 쓸 수 있습니다. "
    f"호출은 {', '.join(sorted(runner.BUILTINS))}, 메서드는 list.append만 지원합니다. "
    "while, break, continue, raise, 타입 검사, f-string, 언패킹, 컴프리헨션, 슬라이싱, dict/set은 쓰지 마세요."
)
QUOTED_DATA = re.compile(r"""'[^'\n]*'|"[^"\n]*"|‘[^’\n]*’|“[^”\n]*”""")
UNSUPPORTED_INSTRUCTION = re.compile(
    r"(?<![A-Za-z0-9_.-])`?(break|continue|while)`?(?![A-Za-z0-9_])\s*(?:구문|반복문|문)?\s*(?:을|를)?\s*"
    r"(?:사용|활용|이용)(?:한다|합니다|하세요|하십시오|하여|해서|해|해야\s*(?:한다|합니다))(?![가-힣])"
    r"(?!\s*(?:안\s*되|금지))"
)


OPERATORS = {ast.Add: "+", ast.Sub: "−", ast.Mult: "×", ast.FloorDiv: "정수 몫", ast.Mod: "나머지",
             ast.Eq: "=", ast.NotEq: "≠", ast.Lt: "<", ast.LtE: "≤", ast.Gt: ">", ast.GtE: "≥"}


class _UnrecognizedRule(Exception):
    """This validated function has no concise description in our rule vocabulary."""


def _expression(node, names):
    """Read the small arithmetic vocabulary used in a learner-facing calculation rule."""
    text = _read_expression(node, names)
    if len(text) > 180:
        raise _UnrecognizedRule
    return text


def _read_expression(node, names):
    match node:
        case ast.Constant(value=n) if type(n) in (int, str, bool):
            return repr(n)
        case ast.Name(id=name) if name in names:
            return names[name]
        case ast.BinOp(left=left, op=op, right=right) | ast.Compare(left=left, ops=[op], comparators=[right]) if type(op) in OPERATORS:
            return f"({_expression(left, names)} {OPERATORS[type(op)]} {_expression(right, names)})"
        case ast.Call(func=ast.Name(id=name), args=[arg]) if name in {"sum", "len", "max", "min", "abs", "sorted"}:
            label = {"sum": "합계", "len": "개수", "max": "최댓값", "min": "최솟값",
                     "abs": "절댓값", "sorted": "오름차순 정렬"}[name]
            return f"{label}({_expression(arg, names)})"
        case ast.IfExp(test=test, body=yes, orelse=no):
            return f"({_expression(test, names)}이면 {_expression(yes, names)}, 아니면 {_expression(no, names)})"
        case ast.UnaryOp(op=ast.USub(), operand=value):
            return f"(−{_expression(value, names)})"
        case ast.UnaryOp(op=ast.Not(), operand=value):
            return f"({_expression(value, names)}의 논리값이 거짓)"
    raise _UnrecognizedRule


def _loop_actions(statements, result, names, collecting):
    lines = []
    names = dict(names)
    for stmt in statements:
        match stmt:
            case ast.AugAssign(target=ast.Name(id=target), op=ast.Add(), value=value) if target == result and not collecting:
                lines.append(f"{_expression(value, names)}을 합산")
            case ast.Assign(targets=[ast.Name(id=target)], value=ast.BinOp(left=ast.Name(id=left), op=ast.Add(), right=value)) if target == left == result and not collecting:
                lines.append(f"{_expression(value, names)}을 합산")
            case ast.Expr(value=ast.Call(func=ast.Attribute(value=ast.Name(id=target), attr="append"),
                                         args=[value])) if target == result and collecting:
                lines.append(f"{_expression(value, names)}을 결과 리스트 끝에 추가")
            case ast.Assign(targets=[ast.Name(id=target)], value=value) if target != result and target not in names:
                names[target] = _expression(value, names)
            case ast.If(test=condition, body=yes, orelse=no) if stmt is statements[-1]:
                rule = f"{_expression(condition, names)}이면 " + ", ".join(_loop_actions(yes, result, names, collecting))
                if no:
                    rule += ", 그렇지 않으면 " + ", ".join(_loop_actions(no, result, names, collecting))
                lines.append(rule)
            case _:
                raise _UnrecognizedRule
    if not lines:
        raise _UnrecognizedRule
    return lines


def _calculation_rule(fn):
    """Describe a known reference exactly, or leave the task's prose and examples to explain it."""
    names = {arg.arg: arg.arg for arg in fn.args.args}
    body = fn.body[1:] if ast.get_docstring(fn) is not None else fn.body
    try:
        rule = _calculation_body(body, names)
    except _UnrecognizedRule:
        return None
    return rule if len(rule) <= 600 else None


def _calculation_body(body, names):
    match body:
        case [ast.Return(value=expr)]:
            return f"{_expression(expr, names)}을 반환하세요."
        case [ast.If(test=test, body=[ast.Return(value=yes)], orelse=no), *rest] if bool(no) != bool(rest):
            return (f"{_expression(test, names)}이면 {_expression(yes, names)}을 반환하세요. "
                    f"그렇지 않으면 {_calculation_body(no or rest, names)}")
        case [ast.Assign(targets=[ast.Name(id=target)], value=initial),
              ast.For(target=ast.Name(id=item), iter=ast.Name(id=items), body=actions, orelse=[]),
              ast.Return(value=ast.Name(id=result))] if (items in names and target == result and item != target
                                                         and item not in names and target not in names):
            collecting = isinstance(initial, ast.List) and not initial.elts
            if collecting:
                start = "빈 결과 리스트"
            elif isinstance(initial, ast.Constant) and type(initial.value) is int:
                start = str(initial.value)
            else:
                raise _UnrecognizedRule
            actions = _loop_actions(actions, result, {**names, item: "각 기록"}, collecting)
            return f"{start}부터 시작해 {items}의 기록 순서대로 처리하세요. " + ". ".join(actions) + "."
    raise _UnrecognizedRule


def _analysis(result, concept_list):
    exercise = _prepare_exercise(result, concept_list)
    problem = exercise["problem"]
    for field, limit in (("title", 120), ("story", 2000), ("intent", 1600)):
        if len(problem[field]) > limit:
            raise RejectedExercise(f"{field} 필드를 {limit}자 이내로 작성하세요.", "description_length")
        if re.search(r"```|\bdef\s+\w+\s*\(|\breturn\s+\S", problem[field]):
            raise RejectedExercise(f"{field} 필드에는 풀이 코드와 코드 블록을 넣지 말고 문제를 문장으로 설명하세요.",
                                   "description_code")
    fn = runner.function(exercise["solution"])
    cases = []
    deadline = monotonic() + 8
    for test in exercise["tests"]:
        _, args, expected = runner.test_case(test)
        # Studio freezes cases as JSON. Python equality alone would also accept True for 1.
        if (any(isinstance(arg, tuple) for arg in args) or isinstance(expected, tuple)
                or not _matches(runner.evaluate_function(fn, args, deadline), expected)):
            raise RejectedExercise("예시의 입력과 출력은 JSON으로 저장할 수 있어야 하고 반환 자료형까지 일치해야 합니다.")
        cases.append({"args": args, "output": expected})
    if not any(case["output"] != cases[0]["output"] for case in cases[1:]):
        raise RejectedExercise("입력에 따라 결과가 달라지는 예시를 포함하세요.")
    rule = _calculation_rule(fn)
    instructions = f'{problem["story"]}\n{problem["intent"]}'
    required = UNSUPPORTED_INSTRUCTION.search(QUOTED_DATA.sub(" ", instructions))
    if required:
        raise RejectedRunnerSyntax(
            f"문제 설명에서 실행기가 지원하지 않는 {required[1]} 사용을 요구합니다. "
            "story와 intent를 실행 가능한 참조 함수의 동작에 맞게 작성하세요.", "description_syntax")
    details = grading_rules(instructions, fn, cases, deadline)
    if details:
        instructions += "\n" + "\n".join(details)
    if rule:
        instructions += f"\n계산 규칙\n{rule}"
    return {
        "title": problem["title"], "story": problem["story"], "intent": instructions,
        "concept": problem["concept"], "starter": exercise["starter_code"], "functionName": fn.name, "cases": cases,
    }


def _operation_pattern(fn):
    # Preserve operations and builtin names. Renaming tracks to planets or
    # changing a threshold alone should not turn a task into a new idea.
    body = fn.body[1:] if ast.get_docstring(fn) is not None else fn.body
    return tuple((type(node), node.id if isinstance(node, ast.Name) and node.id in runner.BUILTINS else None)
                 for statement in body for node in ast.walk(statement))


def _different_operation_feedback(reference):
    fn, cases = reference
    labels = {**OPERATORS, ast.For: "순회", ast.If: "조건", ast.In: "포함 검사", ast.NotIn: "제외 검사"}
    operations = [builtin or labels[node] for node, builtin in _operation_pattern(fn) if builtin or node in labels]
    operations = ", ".join(dict.fromkeys(operations)) or "값 반환"
    outputs = ", ".join(dict.fromkeys(type(c["output"]).__name__ for c in cases))
    return (f"앞선 후보는 인수 {len(fn.args.args)}개, 반환 유형 {outputs}, 연산 {operations}을 사용합니다. "
            "같은 주제에서 다른 결과를 요구하는 문제를 만드세요. 변수명과 상수만 바꾸면 안 됩니다.")


def _similar_reference(first, other):
    first_fn, first_cases = first
    other_fn, other_cases = other
    if len(first_fn.args.args) != len(other_fn.args.args):
        return False
    if _operation_pattern(first_fn) == _operation_pattern(other_fn):
        return True
    # A builtin and a handwritten loop may implement the same task. Compare
    # both directions on the validated examples, without guessing input domains.
    deadline = monotonic() + 8
    for fn, cases in ((first_fn, other_cases), (other_fn, first_cases)):
        for case in cases:
            try:
                actual = runner.evaluate_function(fn, case["args"], deadline)
            except (runner.UnsupportedProgram, ArithmeticError, IndexError, TypeError, ValueError, NameError):
                return False
            if not _matches(actual, case["output"]):
                return False
    return True


def _build_candidate(kind, result, concepts, interest, weak, meta, previous):
    try:
        core = _analysis(result, concepts)
        reference = (runner.function(result["solution"]), core["cases"])
        if previous and _similar_reference(previous, reference):
            raise RejectedExercise("두 후보의 핵심 풀이가 비슷합니다.", "duplicate_project")
        project = _project(kind, core, interest, weak, meta)
        return project, reference
    except (runner.UnsupportedProgram, SyntaxError, ArithmeticError, RecursionError, IndexError, TypeError, NameError):
        raise RejectedExercise("실행기에서 과제의 함수와 단계별 예시를 검증할 수 없습니다.") from None


def _goal_context(result):
    # Only short descriptions and declaration names belong in the repair prompt, never the prior solution.
    data = {}
    for key, limit in (("title", 28), ("intent", 72)):
        value = result.get(key)
        if isinstance(value, str) and not re.search(r"```|\bdef\s|\breturn\s", value):
            data[key] = " ".join(value.split())[:limit]
    declared = result.get("signature")
    if isinstance(declared, str) and declared.strip():
        try:
            node = runner.parse(declared.strip().splitlines()[0] + "\n    pass", 512).body[0]
            if isinstance(node, ast.FunctionDef):
                data["signature"] = f"{node.name}({', '.join(a.arg for a in node.args.args)})"[:64]
        except (ValueError, SyntaxError, IndexError):
            pass
    return "목표 수정: 이전 후보 자료를 참고해 오류를 바로잡으세요. " + json.dumps(data, ensure_ascii=False)


@dataclass
class _CandidateRepair:
    concept: str | None = None
    context: str = ""
    corrections: list[str] = field(default_factory=list)
    goal_failures: int = 0
    syntax_failures: int = 0

    def reject(self, error, detail, result):
        if result is not None:
            self.goal_failures += 1
            self.syntax_failures += isinstance(error, RejectedRunnerSyntax)
            if str(error) == "generate: duplicate_project" or self.syntax_failures >= 2 or self.goal_failures >= 3:
                self.concept = None
                self.context = ("목표 교체: 직전 목표를 버리고 같은 주제에서 새로운 문제를 출제하세요. "
                                "검색·비교·정렬·순서 변환 등 가능한 방식 중 직전과 다른 결과를 고르세요.")
                self.corrections = []
                self.goal_failures = self.syntax_failures = 0
            else:
                self.concept = result["concept"]
                self.context = _goal_context(result)
        self.corrections = [detail, *(prior for prior in self.corrections if prior != detail)]

    def feedback(self):
        latest, *prior = self.corrections
        # Keep the actionable reason and runtime contract ahead of lower-priority history on the 700-char wire.
        notes = [latest[:200], RUNNER_SYNTAX_GUIDE, self.context] if self.context else [latest]
        return "\n".join([*notes, *prior[:2]])[:700]


async def generate_candidates(interest, level, weak_concepts=(), batch_id=None):
    weak = list(weak_concepts or ())
    concepts = list(dict.fromkeys([*CONCEPTS, *weak]))
    client = configured_client()
    payload = {"concept_list": concepts, "level": "중급" if level == "INTERMEDIATE" else "입문",
               "interest": interest, "recent_wrong_concepts": weak, "recent_practiced_concepts": []}
    previous = None
    batch_id = batch_id or str(uuid4())
    accepted_concepts = set()
    projects = []
    try:
        async with asyncio.timeout(GENERATION_TIMEOUT_SECONDS):
            for kind in ("goal", "change"):
                repair = _CandidateRepair()
                tried = set()
                for attempt in range(1, MAX_CANDIDATE_ATTEMPTS + 1):
                    eligible = [c for c in concepts if c not in accepted_concepts]
                    untried = [c for c in eligible if c not in tried] or eligible
                    selection = repair.concept
                    if selection is None:
                        selection = choice([c for c in untried if c in weak] or untried) if accepted_concepts or tried else "auto"
                    request_id = str(uuid4())
                    request = {**payload, "concept": selection}
                    if repair.corrections:
                        request["repair_feedback"] = repair.feedback()
                    result = None
                    try:
                        result, meta = await client.request("generate", request, request_id=request_id)
                        tried.add(result["concept"])
                        project, previous = await asyncio.to_thread(
                            _build_candidate, kind, result, concepts, interest, weak, {**meta, "attempts": attempt}, previous)
                    except CourseworkError as error:
                        reason = str(error)
                        detail = error.feedback if isinstance(error, RejectedExercise) else GENERATION_CORRECTIONS.get(reason)
                        if reason == "generate: duplicate_project" and previous:
                            detail = _different_operation_feedback(previous)
                        transient = reason in TRANSIENT_GENERATION_ERRORS
                        retry = attempt < MAX_CANDIDATE_ATTEMPTS and (detail is not None or transient)
                        log.warning("Studio candidate rejected batch=%s slot=%s attempt=%s upstream=%s "
                                    "retry=%s reason=%s detail=%s", batch_id, kind, attempt, request_id,
                                    retry, reason, detail or "-")
                        if not retry:
                            raise
                        if detail:
                            repair.reject(error, detail, result)
                        if transient:
                            repair.concept = selection
                            await asyncio.sleep(min(attempt, 3))
                        elif selection != "auto":
                            tried.add(selection)
                        continue
                    accepted_concepts.add(result["concept"])
                    projects.append(project)
                    log.info("Studio candidate accepted batch=%s slot=%s attempt=%s upstream=%s",
                             batch_id, kind, attempt, request_id)
                    break
    except TimeoutError:
        log.warning("Studio generation deadline batch=%s slot=%s attempt=%s upstream=%s budget_seconds=%s",
                    batch_id, kind, attempt, request_id, GENERATION_TIMEOUT_SECONDS)
        raise CourseworkError("generate: timeout") from None
    return projects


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


def _project(kind, core, interest, weak, meta):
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
    if kind == "preview":
        items = run(0, *inputs["args"])
        shown = run(1, items, inputs["limit"])
        return {"미리보기": shown, "남은 항목": run(2, len(items), len(shown))}
    if kind == "notification":
        return run(2, run(1, run(0, *inputs["previous"]), run(0, *inputs["current"])))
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
