"""Trusted test parsing and verdicts for the isolated coursework runner."""

import ast
from dataclasses import dataclass
import json
import keyword
from math import isfinite
import os
from pathlib import PurePosixPath
from threading import Lock

import httpx

from . import coursework_runner as legacy


VERSION = "cpython-v1"
QUEUE_SECONDS = 15
_broker_slot = Lock()
MAX_REQUEST = 96 * 1024
MAX_TEST = 1600
MAX_RESULT = 8192
MAX_RESPONSE = legacy.MAX_TESTS * (MAX_RESULT * 3 + 64) + 16
ERRORS = {
    "syntax_error": "SyntaxError",
    "runtime_error": "RuntimeError",
    "timeout": "TimeoutError",
    "output_limit": "OutputLimit",
    "invalid_result": "InvalidResult",
}


class RunnerUnavailable(Exception):
    """The runner did not return usable execution evidence."""


class RunnerServiceUnavailable(RunnerUnavailable):
    """The broker explicitly returned 503, e.g. another process holds its slot."""


@dataclass(frozen=True)
class Case:
    function: str
    arguments: tuple[str, ...]
    expected: object


def enabled():
    return os.getenv("COURSEWORK_RUNNER_ENABLED") == "1"


def _typed(value, depth=0):
    """Compare literal values structurally without conflating bool, int, list, and tuple."""
    kind = type(value)
    legacy.require(depth <= 8)
    if kind is int:
        legacy.require(value.bit_length() <= 128)
    elif kind is float:
        legacy.require(isfinite(value))
    elif kind is str:
        legacy.require(len(value) <= legacy.MAX_LENGTH)
    elif kind in (list, tuple, dict, set):
        legacy.require(len(value) <= legacy.MAX_LENGTH)
        if kind is dict:
            return kind, frozenset(
                (_typed(key, depth + 1), _typed(item, depth + 1)) for key, item in value.items()
            )
        members = (_typed(item, depth + 1) for item in value)
        return kind, frozenset(members) if kind is set else tuple(members)
    else:
        legacy.require(value is None or kind is bool)
    return kind, value


def argument_literals(args):
    legacy.require(isinstance(args, (tuple, list)) and len(args) <= 16)
    for item in args:
        _typed(item)
    arguments = tuple(repr(arg) for arg in args)
    legacy.require(all(len(argument) <= MAX_TEST for argument in arguments))
    return arguments


def literal_case(source, *, limit=MAX_TEST):
    """Read bounded literal arguments and expectation without executing the assertion."""
    statements = legacy.parse(source, limit).body
    legacy.require(len(statements) == 1 and isinstance(statements[0], ast.Assert) and statements[0].msg is None)
    comparison = statements[0].test
    legacy.require(isinstance(comparison, ast.Compare) and len(comparison.ops) == 1
                   and isinstance(comparison.ops[0], ast.Eq))
    call = comparison.left
    legacy.require(isinstance(call, ast.Call) and isinstance(call.func, ast.Name)
                   and not call.keywords and len(call.args) <= 16 and len(call.func.id) <= 128)
    try:
        args = [ast.literal_eval(item) for item in call.args]
        argument_literals(args)
        expected = ast.literal_eval(comparison.comparators[0])
        _typed(expected)
    except (TypeError, ValueError, RecursionError, OverflowError) as error:
        raise legacy.UnsupportedProgram() from error
    return call.func.id, args, expected


def parse_case(source):
    name, args, expected = literal_case(source)
    return Case(name, tuple(map(repr, args)), _typed(expected))


def reference_function(source, name):
    candidates = [node for node in legacy.parse(source, legacy.MAX_SOURCE).body
                  if isinstance(node, ast.FunctionDef) and node.name == name]
    legacy.require(len(candidates) == 1, "Provide one top-level definition of the declared function.")
    return candidates[0]


def starter_signature(declaration):
    """Keep the learner's standalone def independent of private imports and globals."""
    args = declaration.args
    for default in (*args.defaults, *args.kw_defaults):
        if default is not None:
            try:
                _typed(ast.literal_eval(default))
            except (TypeError, ValueError, OverflowError, RecursionError):
                raise legacy.UnsupportedProgram("Use only small literal parameter defaults.") from None

    def deferred(hint):
        if hint is None or isinstance(hint, ast.Constant):
            return hint
        return ast.Constant(value=ast.unparse(hint))

    # This is the parsed public declaration, separate from the reference solution.
    for arg in (*args.posonlyargs, *args.args, *args.kwonlyargs, args.vararg, args.kwarg):
        if arg is not None:
            arg.annotation = deferred(arg.annotation)
    declaration.returns = deferred(declaration.returns)
    return legacy.signature(declaration)


def _exchange(body):
    # The single-host broker rejects overlapping jobs immediately. Serialize
    # Studio, coursework and console calls in this web process before sending.
    if not _broker_slot.acquire(timeout=QUEUE_SECONDS):
        raise RunnerUnavailable()
    try:
        return _send(body)
    finally:
        _broker_slot.release()


def _send(body):
    socket_path = os.getenv("COURSEWORK_RUNNER_UDS", "")
    if not PurePosixPath(socket_path).is_absolute():
        raise RunnerUnavailable()
    try:
        with httpx.Client(transport=httpx.HTTPTransport(uds=socket_path), timeout=35, trust_env=False) as client:
            with client.stream("POST", "http://127.0.0.1/run", content=body,
                               headers={"Content-Type": "application/json", "Accept-Encoding": "identity"}) as response:
                if response.status_code == 503:
                    raise RunnerServiceUnavailable()
                response.raise_for_status()
                if response.headers.get("content-encoding", "identity").lower() != "identity":
                    raise RunnerUnavailable()
                data = bytearray()
                for chunk in response.iter_bytes():
                    if len(data) + len(chunk) > MAX_RESPONSE:
                        raise RunnerUnavailable()
                    data.extend(chunk)
        decoded = json.loads(data)
    except (httpx.HTTPError, ValueError, RecursionError) as error:
        raise RunnerUnavailable() from error
    if not isinstance(decoded, dict) or set(decoded) != {"results"} or not isinstance(decoded["results"], list):
        raise RunnerUnavailable()
    return decoded["results"]


def read_result(result):
    if not isinstance(result, dict):
        raise RunnerUnavailable()
    if set(result) == {"error"} and isinstance(result["error"], str) and result["error"] in ERRORS:
        return None, ERRORS[result["error"]]
    if set(result) != {"value"} or not isinstance(result["value"], str):
        raise RunnerUnavailable()
    try:
        nodes = legacy.parse(result["value"], MAX_RESULT).body
        legacy.require(len(nodes) == 1 and isinstance(nodes[0], ast.Expr))
        observed = ast.literal_eval(nodes[0].value)
        _typed(observed)
    except (SyntaxError, ValueError, TypeError, RecursionError, OverflowError):
        return None, ERRORS["invalid_result"]
    return observed, None


def _result_error(result, expected):
    value, error = read_result(result)
    return error or (None if _typed(value) == expected else "AssertionError")


def run_cases(code, function, cases):
    """Submit only arguments to the sandbox. All verdicts stay in the caller."""
    legacy.require(isinstance(code, str) and 0 < len(code) <= legacy.MAX_SOURCE)
    legacy.require(isinstance(function, str) and function.isidentifier()
                   and not keyword.iskeyword(function) and len(function) <= 128)
    legacy.require(0 < len(cases) <= legacy.MAX_TESTS)
    body = json.dumps({"code": code, "function": function, "cases": cases}, ensure_ascii=False).encode("utf-8")
    legacy.require(len(body) <= MAX_REQUEST)
    results = _exchange(body)
    if len(results) != len(cases):
        raise RunnerUnavailable()
    return results


def run_tests(code, tests):
    legacy.require(0 < len(tests) <= legacy.MAX_TESTS and 0 < len(code) <= legacy.MAX_SOURCE)
    cases = [parse_case(test) for test in tests]
    legacy.require(all(case.function == cases[0].function for case in cases))
    results = run_cases(code, cases[0].function, [case.arguments for case in cases])
    failures = []
    for index, (case, result) in enumerate(zip(cases, results, strict=True), 1):
        error = _result_error(result, case.expected)
        if error is not None:
            failures.append({"test": f"테스트 {index}", "error": error})
    return {"type": "tests", "passed": len(cases) - len(failures), "total": len(cases), "failures": failures}


def run_console(code):
    """Run the entire script and capture its output only inside the existing isolated worker."""
    if not enabled():
        raise RunnerUnavailable()
    program = (
        "def console():\n"
        "    import contextlib, io\n"
        "    with contextlib.redirect_stdout(io.StringIO()) as stream:\n"
        f"        exec(compile({code!r}, '<practice>', 'exec'), {{'__name__': '__main__'}})\n"
        "        return stream.getvalue()[:1600]\n"
    )
    if len(program) > 8000:
        return dict(success=False, error_stage="input", message="실행할 코드가 너무 길어요.", output="")
    body = json.dumps({"code": program, "function": "console", "cases": [[]]}).encode()
    results = _exchange(body)
    if len(results) != 1 or not isinstance(results[0], dict):
        raise RunnerUnavailable()
    result = results[0]
    if result.get("error") in ERRORS:
        return dict(success=False, error_stage="execution", message=ERRORS[result["error"]], output="")
    try:
        value = result.get("value")
        if not isinstance(value, str) or len(value) > MAX_RESULT or not value.startswith(("'", '"')):
            raise RunnerUnavailable()
        output = ast.literal_eval(value)
        if not isinstance(output, str) or len(output) > 1600:
            raise RunnerUnavailable()
        output.encode("utf-8")
    except (ValueError, SyntaxError, RecursionError) as error:
        raise RunnerUnavailable() from error
    return dict(success=True, error_stage=None, output=output)
