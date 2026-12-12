"""Execute one case. This source is passed to CPython inside the sandbox only."""

import ast
import contextlib
import json
import math
import sys


MAX_RESULT = 8192


def literal_result(value):
    remaining = 400

    def check(item, depth):
        nonlocal remaining
        remaining -= 1
        if remaining < 0 or depth > 12:
            raise ValueError
        kind = type(item)
        if item is None or kind is bool:
            return
        if kind is int and item.bit_length() <= 128:
            return
        if kind is float and math.isfinite(item):
            return
        if kind is str and len(item) <= 1600:
            return
        if kind in (list, tuple, set):
            for member in item:
                check(member, depth + 1)
            return
        if kind is dict:
            for key, member in item.items():
                check(key, depth + 1)
                check(member, depth + 1)
            return
        raise ValueError

    check(value, 0)
    literal = repr(value)
    if len(literal.encode("utf-8")) > MAX_RESULT:
        raise OverflowError
    return literal


def one_case(request):
    try:
        code = compile(request["code"], "<coursework>", "exec")
    except (SyntaxError, ValueError, UnicodeError, OverflowError):
        return {"error": "syntax_error"}
    try:
        args = [ast.literal_eval(arg) for arg in request["args"]]
        namespace = {"__name__": "__coursework__"}
        with contextlib.redirect_stdout(sys.stderr):
            exec(code, namespace)
            result = namespace[request["function"]](*args)
    except BaseException:
        return {"error": "runtime_error"}
    try:
        return {"value": literal_result(result)}
    except OverflowError:
        return {"error": "output_limit"}
    except (ValueError, UnicodeError, RecursionError):
        return {"error": "invalid_result"}


if __name__ == "__main__":
    request = json.load(sys.stdin)
    sys.stdout.write(json.dumps(one_case(request), ensure_ascii=True))
