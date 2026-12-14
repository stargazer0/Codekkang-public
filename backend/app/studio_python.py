"""Studio calls into the existing isolated coursework CPython broker."""

import json

from .integrations import coursework_cpython as cpython
from .integrations import coursework_runner as legacy


class ExecutionError(ValueError):
    """The isolated worker ran one case and reported a learner error."""

    def __init__(self, index, error):
        super().__init__(error)
        self.index = index
        self.error = error


def test_case(source, *, limit=cpython.MAX_TEST):
    return cpython.literal_case(source, limit=limit)


def matches(actual, expected):
    """Match nested values by Python type as well as value."""
    try:
        return cpython._typed(actual) == cpython._typed(expected)
    except (legacy.UnsupportedProgram, RecursionError):
        return False


def json_safe(value):
    """A stored example must survive the UTF-8 JSON snapshot without coercion."""
    try:
        encoded = json.dumps(value, ensure_ascii=False, allow_nan=False).encode("utf-8")
        return matches(value, json.loads(encoded))
    except (ValueError, TypeError, RecursionError, OverflowError):
        return False


def evaluate(code, name, arguments):
    """Run each call in its own sandbox and return observed values in input order."""
    legacy.require(isinstance(arguments, (tuple, list)) and 0 < len(arguments) <= legacy.MAX_TESTS)
    cases = [cpython.argument_literals(args) for args in arguments]
    results = cpython.run_cases(code, name, cases)
    observations = [cpython.read_result(result) for result in results]
    for index, (_, error) in enumerate(observations):
        if error is not None:
            raise ExecutionError(index, error)
    return [value for value, _ in observations]
