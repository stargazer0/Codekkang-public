"""Generate and run pinned three-stage projects around a department-authored function."""

import ast
import asyncio
from dataclasses import dataclass, field
from hashlib import sha256
import json
import logging
import re
from random import Random, choice
from time import monotonic, sleep
from uuid import uuid4

from . import ai_failures, studio_python
from .integrations import coursework_cpython as cpython
from .integrations import coursework_runner as runner
from .learning_hints import safe_hints
from .studio_rules import grading_rules
from .studio_interest import candidate_topics
from .studio_review import check_meaning, review_candidate
from .studio_store import step_assertions
from .integrations.coursework_ai import (
    CONCEPTS, CourseworkError, RejectedExercise, RejectedRunnerSyntax, _prepare_exercise, configured_client,
)


# Two independent reviews per candidate share the generation budget. Keep
# enough headroom under the public generation route's 400-second proxy timeout.
GENERATION_TIMEOUT_SECONDS = 350
POOL_GENERATION_TIMEOUT_SECONDS = 900
MAX_CANDIDATE_ATTEMPTS = 5
LEGACY_EXECUTION_ERROR = "함수를 실행할 수 없습니다. 파이썬 문법, 입력 범위와 지원되는 연산을 확인하세요."
log = logging.getLogger("uvicorn.error")

# The department model sees the interest and the drawn problem type. A
# repair_feedback field on a fresh request would suppress that type draw.
STUDIO_EXAMPLE_GUIDE = (
    "스튜디오 출제 기준: 수준과 유형에 맞는 목표 하나. 제목은 실제 반환값과 일치. "
    "예시 입출력은 작은 정수·짧은 문자열·리스트 위주(사전은 문자열 키, 튜플·집합 대신 리스트). "
    "함수명과 docstring은 짧게. tests는 정상과 경계를 구분하는 서로 다른 assert 5개. "
    "예시마다 최소한의 데이터로 직접 계산해 기대값과 자료형을 확인한다."
)

GENERATION_CORRECTIONS = {
    "generate: unknown_concept": "concept_list에 있는 개념 하나를 골라 concept에 정확하게 쓰세요.",
    "generate: concept_mismatch": "요청이 지정한 concept를 그대로 사용하세요.",
    "generate: invalid_json": "generate 응답 전체를 완전한 JSON 객체 하나로 작성하세요.",
    "generate: invalid_response": "generate 응답의 필수 필드와 자료형을 검토해 다시 출제하세요.",
}
TRANSIENT_GENERATION_ERRORS = {"generate: " + code for code in (
    "gpu_busy", "timeout", "network_error", "http_429", "http_500", "http_502", "http_503", "http_504")}
# Offline demos without the sandbox still use the original rotating goal list.
POOL_GOALS = (
    "두 기록의 차이를 비교해 어느 쪽이 목표에 더 가까운지 판정",
    "순서대로 변하는 잔량이 처음 한도를 벗어나는 위치 찾기",
    "이웃한 두 수치가 증가한 횟수 세기",
    "조건을 연속으로 만족하는 최장 구간의 길이 계산",
    "기준에 따라 각 항목에 서로 다른 점수를 부여해 목록 만들기",
    "정렬한 수치에서 가운데 위치의 값 찾기",
    "중복 기록을 제외하고 처음 등장한 순서대로 목록 만들기",
    "두 목록의 같은 위치를 비교해 더 큰 값들로 새 목록 만들기",
    "각 수를 작은 구간으로 분류해 구간별 횟수를 리스트로 반환",
    "최고 기록이 갱신된 위치를 순서대로 목록에 담기",
    "숫자 목록의 각 값에서 최솟값을 뺀 목록 만들기",
    "정해진 간격의 배수까지 남은 양을 각 기록별로 반환",
    "처음 기록에서 마지막 기록까지 얼마나 달라졌는지 부호를 포함한 변화량 반환",
    "두 정수의 합과 차이를 순서대로 담은 리스트 반환",
    "숫자 목록에서 각 값의 제곱을 순서대로 반환",
    "두 자원의 수량 중 더 적은 쪽을 기준으로 만들 수 있는 쌍의 수 계산",
    "목록의 짝수 인덱스에 있는 값만 순서대로 모으기 (0부터 시작)",
    "목록의 최댓값과 최솟값의 차이를 계산하기",
    "각 값이 직전보다 얼마나 변했는지 변화량의 목록 반환",
    "수량과 단위당 비용으로 총비용 계산",
    "정수 목록에서 0이 아닌 첫 번째 값 찾기",
    "목록에서 연속된 같은 값을 하나로 압축한 리스트 반환",
    "양의 정수 두 개를 받아 필요한 묶음 수를 올림 나눗셈으로 구하기",
    "목록의 각 값과 목표치의 차이의 절댓값을 리스트로 반환",
    "여러 차례 기록의 누적 합을 순서대로 담은 목록 반환",
    "세 정수 중 가장 큰 두 값의 합을 반환",
    "주어진 번호가 목록에 나온 횟수 반환",
    "목록의 모든 값의 곱 구하기",
    "두 정수를 더해 주어진 크기로 묶은 뒤 남은 수 구하기",
    "정수 하나를 받아 몫과 나머지로 단위를 바꾸고 두 정수의 리스트 반환",
    "홀수 값과 짝수 값의 개수를 각각 세어 리스트로 반환",
    "정수 목록에서 양수인 값만 모두 합한 정수 반환",
    "목록에 같은 값이 이어지는 횟수 세기",
    "주어진 정수의 각 배수를 1배부터 지정된 횟수까지 리스트로 반환",
    "목록에서 최솟값과 같은 모든 위치를 반환",
    "목록의 전체 길이와 합계를 두 원소 리스트로 반환",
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
        case ast.Call(func=ast.Name(id=name), args=[arg], keywords=[]) if name in {"sum", "len", "max", "min", "abs", "sorted"}:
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


def _discarded_example(fn, source, number, deadline):
    detail = "함수 이름과 인수 형식을 확인하고 서로 다른 입력으로 assert를 다시 작성하세요."
    try:
        name, args, expected = runner.test_case(source)
        if name == fn.name:
            actual = runner.evaluate_function(fn, args, deadline)
            if not _matches(actual, expected):
                call = f"{name}({', '.join(map(repr, args))})"
                detail = f"{call[:64]}의 기대값 {repr(expected)[:32]}과 실제 반환값 {repr(actual)[:32]}이 다릅니다. 지문에 맞게 고치세요."
    except (runner.UnsupportedProgram, SyntaxError, ArithmeticError, IndexError, TypeError, ValueError, NameError):
        pass
    error = RejectedExercise(f"채점 예시 {number}: {detail}", "grading_example")
    error.review_criteria = f"채점 예시 {number}"
    return error


def _check_example(fn, index, args, expected):
    if len(args) != len(fn.args.args):
        raise RejectedExercise("모든 예시에서 함수의 매개변수를 빠짐없이 전달하세요.", "signature_mismatch")
    if not studio_python.json_safe(args) or not studio_python.json_safe(expected):
        raise RejectedExercise(f"예시 {index}의 입력과 반환값은 JSON 저장 후에도 자료형이 같아야 합니다. "
                               "튜플과 집합은 리스트로, 딕셔너리 키는 문자열로 바꿔 예시와 반환값을 맞추세요.")


def _run_reference(source, name, arguments):
    # A separate process may hold the broker even after our local queue
    # cleared. Only retry prompt 503s, outside the lock, on the build thread.
    deadline = monotonic() + 7
    for delay in (1, 2, 3):
        start = monotonic()
        try:
            return studio_python.evaluate(source, name, arguments)
        except cpython.RunnerServiceUnavailable:
            if monotonic() - start >= 1 or monotonic() + delay > deadline:
                raise
            sleep(delay)
    return studio_python.evaluate(source, name, arguments)


def _verify_studio_cases(source, fn, parsed):
    # Reject unsavable examples before taking the shared sandbox slot.
    for index, (_, args, expected) in enumerate(parsed, 1):
        _check_example(fn, index, args, expected)
    try:
        observed = _run_reference(source, fn.name, [args for _, args, _ in parsed])
    except studio_python.ExecutionError as error:
        raise RejectedExercise(f"예시 {error.index + 1} 실행 중 {error.error}. "
                               "입력 범위와 경계값 처리를 확인하세요.") from None
    for index, ((_, args, expected), actual) in enumerate(zip(parsed, observed, strict=True), 1):
        if not _matches(actual, expected):
            # Only send a short counterexample back to the author. Do not
            # substitute the solution's output for an independent expectation.
            error = RejectedExercise("지문에 따라 풀이와 모든 예시의 값·자료형을 검산하세요.")
            error.counterexample = (
                f"예시 {index} 입력 인수 {repr(args)[:78]}, 기대값 {repr(expected)[:52]}, "
                f"실제 반환값 {repr(actual)[:52]}."
            )
            error.review_criteria = "채점 예시의 일치"
            raise error


def _analysis(result, concept_list):
    isolated = cpython.enabled()
    exercise = _prepare_exercise(result, concept_list, use_cpython=isolated, verify_cases=_verify_studio_cases)
    problem = exercise["problem"]
    for field, limit in (("title", 120), ("story", 2000), ("intent", 1600)):
        if len(problem[field]) > limit:
            raise RejectedExercise(f"{field} 필드를 {limit}자 이내로 작성하세요.", "description_length")
        if re.search(r"```|\bdef\s+\w+\s*\(|\breturn\s+\S", problem[field]):
            raise RejectedExercise(f"{field} 필드에는 풀이 코드와 코드 블록을 넣지 말고 문제를 문장으로 설명하세요.",
                                   "description_code")
    source = exercise["solution"]
    fn = (cpython.reference_function(source, _starter(exercise["starter_code"]).name)
          if isolated else runner.function(source))
    if isolated and (len(problem["signature"]) > 300 or fn.args.posonlyargs or fn.args.kwonlyargs
                     or fn.args.vararg or fn.args.kwarg):
        raise RejectedExercise("단계별 예시에서 이름과 입력을 연결할 수 있게 간결한 고정 매개변수로 작성하세요.",
                               "signature_mismatch")
    deadline = monotonic() + 8
    if not isolated and len(exercise["tests"]) != len(result["tests"]):
        accepted = set(exercise["tests"])
        for number, statement in enumerate(result["tests"], 1):
            if not isinstance(statement, str) or statement not in accepted:
                raise _discarded_example(fn, statement, number, deadline)
            accepted.remove(statement)

    def evaluate(args):
        if isolated:
            return studio_python.evaluate(source, fn.name, [args])[0]
        return runner.evaluate_function(fn, args, deadline)

    cases = []
    for index, test in enumerate(exercise["tests"], 1):
        _, args, expected = studio_python.test_case(test) if isolated else runner.test_case(test)
        if not isolated:
            _check_example(fn, index, args, expected)
            if not _matches(evaluate(args), expected):
                raise RejectedExercise("예시와 실제 반환값은 자료형까지 일치해야 합니다.")
        cases.append({"args": args, "output": expected})
    if not any(not _matches(case["output"], cases[0]["output"]) for case in cases[1:]):
        raise RejectedExercise("입력에 따라 결과가 달라지는 예시를 포함하세요.")
    rule = _calculation_rule(fn)
    instructions = f'{problem["story"]}\n{problem["intent"]}'
    required = UNSUPPORTED_INSTRUCTION.search(QUOTED_DATA.sub(" ", instructions))
    if not isolated and required:
        raise RejectedRunnerSyntax(
            f"문제 설명에서 실행기가 지원하지 않는 {required[1]} 사용을 요구합니다. "
            "story와 intent를 실행 가능한 참조 함수의 동작에 맞게 작성하세요.", "description_syntax")
    details = grading_rules(instructions, fn, cases, evaluate)
    check_meaning(problem, fn, cases, evaluate)
    if details:
        instructions += "\n" + "\n".join(details)
    if rule:
        instructions += f"\n계산 규칙\n{rule}"
    return {
        "title": problem["title"], "story": problem["story"], "intent": instructions,
        "hints": safe_hints(result.get("hints"), solution=exercise["solution"]),
        "concept": problem["concept"], "starter": exercise["starter_code"], "functionName": fn.name, "cases": cases,
    }


def _operation_pattern(fn):
    # Preserve operations and builtin names. Renaming tracks to planets or
    # changing a threshold alone should not turn a task into a new idea.
    body = fn.body[1:] if ast.get_docstring(fn) is not None else fn.body
    def operation(node):
        if isinstance(node, ast.Name) and node.id in runner.BUILTINS:
            return node.id
        if isinstance(node, ast.Attribute):
            return node.attr
        if isinstance(node, ast.keyword):
            return node.arg
        return None

    return tuple((type(node), operation(node)) for statement in body for node in ast.walk(statement))


def _threshold_filter(fn):
    """Recognize a single pass that collects matches, including when it collects their indices."""
    body = fn.body[1:] if ast.get_docstring(fn) is not None else fn.body
    if len(body) != 3:
        return False
    initialize, loop, finish = body
    match initialize, finish:
        case ast.Assign(targets=[ast.Name(id=target)], value=ast.List(elts=[])), ast.Return(value=ast.Name(id=result)) if target == result:
            pass
        case _:
            return False
    if not isinstance(loop, ast.For) or loop.orelse or len(loop.body) != 1:
        return False
    match loop.body[0]:
        case ast.If(test=ast.Compare(ops=[ast.Lt() | ast.LtE() | ast.Gt() | ast.GtE() | ast.Eq()], comparators=[bound]),
                    body=[ast.Expr(value=ast.Call(func=ast.Attribute(value=ast.Name(id=out), attr="append"), args=[_]))], orelse=[]):
            return (out == target and (isinstance(bound, ast.Constant) and type(bound.value) in (int, float)
                                       or isinstance(bound, ast.Name) and bound.id in {a.arg for a in fn.args.args}))
    return False


def _sums_list(fn, cases):
    if not any(isinstance(node, ast.Add) or isinstance(node, ast.Name) and node.id == "sum" for node in ast.walk(fn)):
        return False
    for case in cases:
        args = case["args"]
        lists = [arg for arg in args if isinstance(arg, list)]
        offsets = [arg for arg in args if type(arg) in (int, float)]
        if (len(lists) != 1 or len(offsets) + 1 != len(args)
                or any(type(n) not in (int, float) for n in lists[0])
                or type(case["output"]) not in (int, float) or sum(lists[0]) + sum(offsets) != case["output"]):
            return False
    return True


@dataclass
class _Reference:
    """Kept in memory only until the current batch is reviewed."""
    fn: ast.FunctionDef
    cases: list
    source: str | None = None


def _different_operation_feedback(reference):
    fn, cases = reference.fn, reference.cases
    labels = {**OPERATORS, ast.For: "순회", ast.If: "조건", ast.In: "포함 검사", ast.NotIn: "제외 검사"}
    operations = [builtin or labels[node] for node, builtin in _operation_pattern(fn) if builtin or node in labels]
    operations = ", ".join(dict.fromkeys(operations)) or "값 반환"
    if _threshold_filter(fn):
        return ("앞선 후보는 임계값 필터입니다. 비교 기준이나 반환 항목을 값에서 인덱스로만 바꾸지 마세요. "
                "같은 주제에서 필터링과 다른 풀이가 필요한 문제를 출제하세요.")
    if _sums_list(fn, cases):
        return (f"앞선 후보는 목록 합산({operations})입니다. 시작 점수나 인수를 추가해도 같은 합산입니다. "
                "같은 주제에서 누적 합계와 다른 결과·풀이를 요구하세요.")
    outputs = ", ".join(dict.fromkeys(type(c["output"]).__name__ for c in cases))
    return (f"앞선 후보는 인수 {len(fn.args.args)}개, 반환 유형 {outputs}, 연산 {operations}을 사용합니다. "
            "같은 주제에서 다른 결과를 요구하는 문제를 만드세요. 변수명과 상수만 바꾸면 안 됩니다.")


def operation_key(fn, cases):
    """Keep a comparable operation fingerprint without storing the reference solution."""
    if _threshold_filter(fn):
        return "threshold-filter"
    if _sums_list(fn, cases):
        return "list-sum"
    pattern = [(node.__name__, builtin) for node, builtin in _operation_pattern(fn)]
    return sha256(json.dumps([len(fn.args.args), pattern]).encode()).hexdigest()


def _similar_reference(first, other):
    first_fn, first_cases = first.fn, first.cases
    other_fn, other_cases = other.fn, other.cases
    if _threshold_filter(first_fn) and _threshold_filter(other_fn):
        return True
    if _sums_list(first_fn, first_cases) and _sums_list(other_fn, other_cases):
        return True
    if len(first_fn.args.args) != len(other_fn.args.args):
        return False
    if _operation_pattern(first_fn) == _operation_pattern(other_fn):
        return True
    # A builtin and a handwritten loop may implement the same task. Compare
    # both directions on the validated examples, without guessing input domains.
    deadline = monotonic() + 8
    for ref, cases in ((first, other_cases), (other, first_cases)):
        for case in cases:
            try:
                if ref.source is not None:
                    actual = studio_python.evaluate(ref.source, ref.fn.name, [case["args"]])[0]
                else:
                    actual = runner.evaluate_function(ref.fn, case["args"], deadline)
            except (runner.UnsupportedProgram, ArithmeticError, IndexError, TypeError, ValueError, NameError):
                return False
            if not _matches(actual, case["output"]):
                return False
    return True


def _build_candidate(result, concepts, interest, weak, meta, accepted):
    try:
        core = _analysis(result, concepts)
        source = result["solution"]
        fn = cpython.reference_function(source, core["functionName"])
        reference = _Reference(fn, core["cases"], source if cpython.enabled() else None)
        for title, prior in accepted:
            if title == core["title"].casefold() or _similar_reference(prior, reference):
                error = RejectedExercise("앞선 후보와 제목이나 핵심 풀이가 비슷합니다.", "duplicate_project")
                error.duplicate_reference = prior
                raise error
        project = _learning_project(core, interest, weak, {**meta, "operationKey": operation_key(fn, core["cases"])})
        if reference.source:
            for statement in step_assertions(project["steps"][-1]):
                studio_python.test_case(statement, limit=cpython.MAX_REQUEST)
        return project, reference
    except studio_python.ExecutionError as error:
        raise RejectedExercise(f"추가 검증 입력에서 {error.error} 오류가 발생합니다. 경계값과 자료형을 확인하세요.",
                               "grading_example") from None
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
    last_example: str = ""

    def reject(self, error, detail, result):
        # An actual/expected pair belongs only to one version of the function.
        # Never carry stale values into a different draft or a new goal.
        self.last_example = getattr(error, "counterexample", "")
        if result is not None:
            self.goal_failures += 1
            self.syntax_failures += isinstance(error, RejectedRunnerSyntax)
            if str(error) == "generate: duplicate_project" or self.syntax_failures >= 2 or self.goal_failures >= 3:
                self.concept = None
                self.context = ("목표 교체: 직전 목표를 버리고 같은 주제에서 새로운 문제를 출제하세요. "
                                "검색·비교·정렬·순서 변환 등 가능한 방식 중 직전과 다른 결과를 고르세요.")
                self.corrections = []
                self.last_example = ""
                self.goal_failures = self.syntax_failures = 0
            else:
                self.concept = result["concept"]
                self.context = _goal_context(result)
        self.corrections = [detail, *(prior for prior in self.corrections if prior != detail)]

    def feedback(self):
        latest, *prior = self.corrections
        if self.last_example:
            latest = f"{self.last_example} {latest}"
        notes = [latest[:300], self.context] if self.context else [latest]
        return "\n".join([*notes, *prior[:2]])[:700]


@dataclass
class _Draft:
    selection: str
    request_id: str
    task: asyncio.Task

    async def discard(self):
        self.task.cancel()
        await asyncio.gather(self.task, return_exceptions=True)


async def generate_candidates(interest, level, weak_concepts=(), batch_id=None, *, count=2,
                              on_candidate=None, is_recent=None, can_prefetch=None):
    weak = list(weak_concepts or ())
    concepts = list(dict.fromkeys([*CONCEPTS, *weak]))
    client = configured_client()
    payload = {"concept_list": concepts, "level": "중급" if level == "INTERMEDIATE" else "입문",
               "recent_wrong_concepts": weak, "recent_practiced_concepts": []}
    batch_id = batch_id or str(uuid4())
    topics = candidate_topics(interest, batch_id, count)
    accepted = []
    accepted_concepts = set()
    projects = []
    streaming = on_candidate is not None
    # A repair skips the department server's problem-type rotation. Give it a
    # clean first request for every CPython slot, including prefetches.
    isolated = cpython.enabled()
    goals = Random(batch_id).sample(POOL_GOALS, count) if streaming and not isolated else []
    timeout = POOL_GENERATION_TIMEOUT_SECONDS if streaming or count > 2 else GENERATION_TIMEOUT_SECONDS
    ahead = None

    def start(slot, used, tried, repair):
        selection = repair.concept
        if selection is None:
            eligible = [c for c in concepts if c not in used] or concepts
            untried = [c for c in eligible if c not in tried] or eligible
            selection = choice([c for c in untried if c in weak] or untried) if used or tried else "auto"
        request_id = str(uuid4())
        request = {**payload, "concept": selection, "interest": topics[slot - 1]}
        if isolated:
            request["interest"] += "\n" + STUDIO_EXAMPLE_GUIDE
        if repair.corrections:
            request["repair_feedback"] = repair.feedback()
        elif goals:
            request["repair_feedback"] = f"관심사에 어울리는 구체적인 상황에서 다음 목표를 응용하세요. {goals[slot - 1]}."
        return _Draft(selection, request_id, asyncio.create_task(
            client.request("generate", request, request_id=request_id)))

    try:
        async with asyncio.timeout(timeout):
            for slot, topic in enumerate(topics, 1):
                repair = _CandidateRepair()
                tried = set()
                previous = accepted[-1][1] if accepted else None
                look_ahead = streaming and slot < count
                for attempt in range(1, MAX_CANDIDATE_ATTEMPTS + 1):
                    draft = ahead or start(slot, accepted_concepts, tried, repair)
                    ahead = None
                    selection, request_id = draft.selection, draft.request_id
                    result = None
                    try:
                        result, meta = await draft.task
                        tried.add(result["concept"])
                        project, reference = await asyncio.to_thread(
                            _build_candidate, result, concepts, topic, weak, {**meta, "attempts": attempt}, accepted)
                        if is_recent and is_recent(project):
                            error = RejectedExercise("최근에 제공했거나 대기 중인 문제와 겹칩니다.", "duplicate_project")
                            error.duplicate_reference = reference
                            raise error
                        # Only draft the next raw response. Its duplicate checks, pair
                        # review and publication must see this card's final approval.
                        if look_ahead and (can_prefetch is None or await can_prefetch()):
                            look_ahead = False
                            ahead = start(slot + 1, accepted_concepts | {result["concept"]}, set(), _CandidateRepair())
                        project["generation"].update(await review_candidate(
                            client, topic, payload["level"], result, project, previous.fn if previous else None))
                    except cpython.RunnerUnavailable:
                        await ai_failures.record(request_id, "studio_generate", "generate: runner_unavailable",
                                                 batch_id=batch_id, slot=slot, attempt=attempt)
                        raise
                    except CourseworkError as error:
                        if ahead:
                            await ahead.discard()
                            ahead = None
                        reason = str(error)
                        detail = error.feedback if isinstance(error, RejectedExercise) else GENERATION_CORRECTIONS.get(reason)
                        duplicate = getattr(error, "duplicate_reference", None)
                        if duplicate is not None:
                            detail = _different_operation_feedback(duplicate)
                        transient = reason in TRANSIENT_GENERATION_ERRORS
                        retry = attempt < MAX_CANDIDATE_ATTEMPTS and (detail is not None or transient)
                        await ai_failures.record(
                            request_id, "studio_generate", reason, batch_id=batch_id, slot=slot, attempt=attempt,
                            review_id=getattr(error, "review_id", None), criteria=getattr(error, "review_criteria", None),
                        )
                        log.warning("Studio candidate rejected batch=%s slot=%s attempt=%s upstream=%s "
                                    "retry=%s reason=%s detail=%s review=%s", batch_id, slot, attempt, request_id,
                                    retry, reason, getattr(error, "review_criteria", detail) or "-",
                                    getattr(error, "review_id", "-"))
                        if not retry:
                            if streaming and detail:
                                break  # Exhausting one goal does not invalidate independent slots.
                            raise
                        if detail:
                            repair.reject(error, detail, result)
                        if transient:
                            repair.concept = selection
                            await asyncio.sleep(min(attempt, 3))
                        elif selection != "auto":
                            tried.add(selection)
                        continue
                    accepted.append((project["title"].casefold(), reference))
                    accepted_concepts.add(result["concept"])
                    projects.append(project)
                    log.info("Studio candidate accepted batch=%s slot=%s attempt=%s upstream=%s",
                             batch_id, slot, attempt, request_id)
                    if streaming and not await on_candidate(project):
                        return projects  # Yield to a waiting learner or a newer lease.
                    break
    except TimeoutError:
        log.warning("Studio generation deadline batch=%s slot=%s attempt=%s upstream=%s budget_seconds=%s",
                    batch_id, slot, attempt, request_id, timeout)
        raise CourseworkError("generate: timeout") from None
    finally:
        if ahead:
            await ahead.discard()
    return projects


def _starter(source):
    declaration = runner.parse(source, runner.MAX_SOURCE).body
    runner.require(len(declaration) == 1 and isinstance(declaration[0], ast.FunctionDef))
    return declaration[0]


def _learning_project(core, interest, weak, meta):
    """Teach the actual task in cumulative steps with a single evolving learner function."""
    cases = core["cases"]
    def size(case):
        return sum(len(arg) if isinstance(arg, (str, list)) else 1 for arg in case["args"])

    ordinary = [c for c in cases if not any(arg in ([], "") for arg in c["args"])]
    preview = max(ordinary or cases, key=size)
    basic = min(ordinary or cases, key=size)
    # Keep a contrasting outcome for the second stage and at least one untested case for the final stage.
    others = [c for c in cases if c is not basic]
    contrasting = next(c for c in [*ordinary, *others] if not _matches(c["output"], basic["output"]))
    regular = [c for c in ordinary if c is not basic and c is not contrasting]
    middle = [contrasting, *regular[:max(0, len(cases) - 3)]]
    remaining = [c for c in others if all(c is not taken for taken in middle)]
    stages = []
    for title, direction, examples in [
        ("기본 입력 구현", "첫 예시의 입력과 반환값을 확인하고 함수를 작성하세요.", [basic]),
        (core["title"], "앞 단계의 함수를 이어서 구현해 다른 결과가 나오는 입력까지 처리하세요.", [*middle, basic]),
        ("전체 입력 검증", "추가 예시를 확인하고 앞서 통과한 입력까지 모두 처리하도록 함수를 완성하세요.",
         [*remaining, *middle, basic]),
    ]:
        stages.append({"title": title, "instructions": core["intent"] + "\n" + direction, "starterCode": core["starter"],
                       "functionName": core["functionName"], "cases": examples})
    concept = core["concept"]
    reason = f"최근 복습한 {concept} 개념을 연습합니다." if concept in weak else f"연습할 개념은 {concept}입니다."
    inputs = dict(zip((a.arg for a in _starter(core["starter"]).args.args), preview["args"], strict=True))
    runtime = {"runner_version": cpython.VERSION} if cpython.enabled() else {}
    return {**runtime, "version": 3, "kind": "progressive", "title": core["title"], "summary": core["story"],
            "themeInterest": interest, "reason": f"관심사 ‘{interest}’에서 사용하는 문제입니다. {reason}",
            "steps": stages, "hints": core["hints"],
            "scenarios": [{"input": inputs, "output": preview["output"]}], "generation": meta}


def public_project(snapshot):
    steps = []
    for step in snapshot["steps"]:
        public = {key: step[key] for key in ("title", "instructions", "starterCode")}
        # Older beginner snapshots embedded a local hint in every instruction.
        legacy = re.search(r"(?m)^힌트 · ([^\n]+)\n?", public["instructions"])
        hints = step.get("hints", snapshot.get("hints"))
        if legacy:
            public["instructions"] = public["instructions"].replace(legacy.group(), "").rstrip()
            hints = hints or [legacy[1]]
        public["hints"] = safe_hints(hints)
        public["examples"] = [{"input": c["args"], "output": c["output"]} for c in step["cases"][:2]]
        steps.append(public)
    return {key: snapshot[key] for key in ("title", "summary", "reason")} | {
        "preview": snapshot["scenarios"][0], "steps": steps}


def _composed(kind, run, inputs):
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
    return studio_python.matches(actual, expected)


def check_step(snapshot, step_index, code, previous_codes):
    """Run the learner's functions; the final step must pass both unit and connected examples."""
    def failed(message):
        return {"passed": False, "feedback": message, "output": None}

    step = snapshot["steps"][step_index]
    isolated = cpython.enabled()
    version = snapshot.get("runner_version")
    if version is not None and (version != cpython.VERSION or not isolated):
        raise cpython.RunnerUnavailable()
    deadline = monotonic() + 8
    try:
        fn = cpython.reference_function(code, step["functionName"]) if isolated else runner.function(code)
        if fn.name != step["functionName"] or len(fn.args.posonlyargs) + len(fn.args.args) != len(step["cases"][0]["args"]):
            return failed("제시된 함수 이름과 매개변수 개수를 확인하세요.")
        cases = step["cases"]
        values = (studio_python.evaluate(code, fn.name, [case["args"] for case in cases]) if isolated else
                  [runner.evaluate_function(fn, case["args"], deadline) for case in cases])
        for case, value in zip(cases, values, strict=True):
            if not _matches(value, case["output"]):
                return failed(f"입력 {case['args']!r}일 때 {case['output']!r}을 반환해야 합니다. 반환값을 확인하세요.")
        if step_index < len(snapshot["steps"]) - 1:
            return {"passed": True, "feedback": "단계 테스트를 모두 통과했습니다.", "output": None}
        if len(previous_codes) != step_index:
            return failed("이전 단계의 풀이를 확인하세요.")
        if snapshot["kind"] == "progressive":
            preview = snapshot["scenarios"][0]
            # JSON object key order need not survive DB storage. Bind by the published parameter names.
            names = [a.arg for a in _starter(step["starterCode"]).args.args]
            args = [preview["input"][name] for name in names]
            # The preview normally is one of the final tests. Reuse that sandbox result.
            output = next((v for case, v in zip(cases, values) if _matches(case["args"], args)), ...)
            if output is ...:
                output = (studio_python.evaluate(code, fn.name, [args])[0] if isolated
                          else runner.evaluate_function(fn, args, deadline))
            if not _matches(output, preview["output"]):
                return failed("완성 예시의 입력과 결과를 확인하세요.")
            return {"passed": True, "feedback": "작성한 함수가 모든 단계의 채점 예시를 통과했습니다.", "output": output}
        # Older projects connect different functions across stages.
        sources = [*previous_codes, code]
        functions = [] if isolated else [runner.function(source) for source in previous_codes] + [fn]

        def run(index, *args):
            if isolated:
                name = snapshot["steps"][index]["functionName"]
                return studio_python.evaluate(sources[index], name, [list(args)])[0]
            return runner.evaluate_function(functions[index], args, deadline)

        for i, scenario in enumerate(snapshot["scenarios"]):
            output = _composed(snapshot["kind"], run, scenario["input"])
            if not _matches(output, scenario["output"]):
                return failed("함수를 연결한 결과가 예상 출력과 다릅니다. 각 단계의 입력과 반환값을 확인하세요.")
            if i == 0:
                preview_output = output
        return {"passed": True, "feedback": "세 함수를 연결해 전체 예시를 모두 통과했습니다.", "output": preview_output}
    except studio_python.ExecutionError as error:
        return failed(f"실행 중 {error.error} 오류가 발생했습니다. 함수와 입력값을 확인하세요.")
    except (runner.UnsupportedProgram, SyntaxError, ArithmeticError, IndexError, TypeError, ValueError, NameError, RecursionError):
        if isolated:
            return failed("파이썬 문법과 제시된 함수 이름, 입력값을 확인하세요.")
        return failed(LEGACY_EXECUTION_ERROR)
