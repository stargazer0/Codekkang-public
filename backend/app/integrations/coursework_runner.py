"""Run small, single-function Python exercises by interpreting a bounded AST.

Only Python scalar values and flat collections enter the interpreter. Neither
submitted source nor test source is handed to Python's code execution APIs.
"""

import ast
import builtins
import math
import operator
from time import monotonic


class UnsupportedProgram(ValueError):
    """The source exceeds the supported language or resource limits."""


MAX_SOURCE = 8000
MAX_TESTS = 24
MAX_LENGTH = 256
BINARY = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
          ast.Div: operator.truediv, ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod}
UNARY = {ast.UAdd: operator.pos, ast.USub: operator.neg, ast.Not: operator.not_}
COMPARE = {ast.Eq: operator.eq, ast.NotEq: operator.ne, ast.Lt: operator.lt, ast.LtE: operator.le,
           ast.Gt: operator.gt, ast.GtE: operator.ge, ast.In: lambda a, b: a in b,
           ast.NotIn: lambda a, b: a not in b}
BUILTINS = {"sum": sum, "len": len, "min": min, "max": max, "abs": abs, "sorted": sorted,
            "range": range, "all": all, "any": any, "int": int, "float": float,
            "bool": bool, "list": list, "tuple": tuple}
SYNTAX = {
    ast.Return, ast.Pass, ast.Assign, ast.AugAssign, ast.For, ast.If, ast.Expr,
    ast.Constant, ast.Name, ast.Load, ast.Store, ast.List, ast.Tuple, ast.Subscript,
    ast.IfExp, ast.BinOp, ast.UnaryOp, ast.BoolOp, ast.And, ast.Or, ast.Compare,
    ast.Call, ast.Attribute, *BINARY, *UNARY, *COMPARE,
}


def require(condition, reason=""):
    if not condition:
        raise UnsupportedProgram(reason)


def bounded(value):
    kind = type(value)
    if kind is int:
        require(value.bit_length() <= 128)
    elif kind is float:
        require(math.isfinite(value))
    elif kind is range:
        try:
            require(len(value) <= MAX_LENGTH)
        except OverflowError as error:
            raise UnsupportedProgram() from error
    elif kind is str:
        require(len(value) <= MAX_LENGTH)
    elif kind in (list, tuple):
        require(len(value) <= MAX_LENGTH)
        for item in value:
            require(type(item) in (int, bool, float, str, type(None)))
            bounded(item)
    else:
        require(value is None or kind is bool)
    return value


def parse(source, limit):
    require(isinstance(source, str) and 0 < len(source) <= limit)
    try:
        tree = ast.parse(source)
        require(sum(1 for _ in ast.walk(tree)) <= 400)
        return tree
    except (ValueError, RecursionError, OverflowError) as error:
        raise UnsupportedProgram() from error


def function(source):
    body = parse(source, MAX_SOURCE).body
    require(len(body) == 1 and isinstance(body[0], ast.FunctionDef),
            "Provide a single def with no other top-level statements.")
    fn = body[0]
    args = fn.args
    require(not (fn.decorator_list or getattr(fn, "type_params", ()) or args.defaults or args.kwonlyargs
                 or args.posonlyargs or args.vararg or args.kwarg),
            "Use plain positional parameters without defaults, decorators or type parameters.")
    names = [arg.arg for arg in args.args]
    require(len(names) == len(set(names)) and len(names) <= 8 and fn.name not in BUILTINS,
            "Use at most eight distinct parameters and a function name different from the supported builtins.")
    # Annotations are never evaluated. Allow only simple data type descriptions.
    for annotation in [fn.returns, *(a.annotation for a in args.args)]:
        if annotation is not None:
            annotation_hint = "Omit annotations or use simple int, float, str, bool, list or tuple annotations."
            require(all(type(n) in (ast.Name, ast.Subscript, ast.Tuple, ast.Load, ast.Constant)
                        for n in ast.walk(annotation)), annotation_hint)
            require(all(not isinstance(n, ast.Name) or n.id in
                        {"int", "float", "str", "bool", "list", "tuple", "List", "Tuple"}
                        for n in ast.walk(annotation)), annotation_hint)
            require(all(not isinstance(n, ast.Constant) or n.value is None for n in ast.walk(annotation)), annotation_hint)
    locals_ = set(names)
    callees = {n.func for n in ast.walk(fn) if isinstance(n, ast.Call)}
    for statement in fn.body:
        for n in ast.walk(statement):
            if type(n) not in SYNTAX:
                raise UnsupportedProgram(f"{type(n).__name__} is unsupported. Use simple assignments, for, if and return.")
            if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store):
                locals_.add(n.id)
            if isinstance(n, ast.Name) and n.id in BUILTINS:
                require(n in callees, "Use a supported builtin only as the function in a direct call.")
            if isinstance(n, ast.Assign):
                require(len(n.targets) == 1 and isinstance(n.targets[0], ast.Name),
                        "Assign to one variable at a time. Use list.append(value) to build a list.")
            if isinstance(n, (ast.AugAssign, ast.For)):
                require(isinstance(n.target, ast.Name), "Use one variable as the target of a for loop or augmented assignment.")
            if isinstance(n, ast.Attribute):
                require(n.attr == "append", "The only supported method is list.append(value).")
            if isinstance(n, ast.Call):
                require(not n.keywords, "Use positional arguments in calls.")
                if isinstance(n.func, ast.Name):
                    if n.func.id not in BUILTINS:
                        # Only echo known Python names, never generated identifiers or source.
                        name = n.func.id if n.func.id in vars(builtins) else "This function"
                        raise UnsupportedProgram(f"{name} is unsupported. Use a supported builtin or an explicit loop.")
                else:
                    require(isinstance(n.func, ast.Attribute) and n.func.attr == "append" and len(n.args) == 1,
                            "Call a supported builtin directly or use list.append(value).")
    # In Python any assignment shadows a builtin throughout the function.
    require(locals_.isdisjoint(BUILTINS) and "__debug__" not in locals_,
            "Give parameters and local variables names different from the supported builtins and __debug__.")
    return fn


def signature(fn):
    hint = f" -> {ast.unparse(fn.returns)}" if fn.returns is not None else ""
    return f"def {fn.name}({ast.unparse(fn.args)}){hint}:"


def test_case(source):
    """Only a single direct assertion against literal inputs/results is evidence."""
    statements = parse(source, 1600).body
    require(len(statements) == 1 and isinstance(statements[0], ast.Assert) and statements[0].msg is None)
    cmp = statements[0].test
    require(isinstance(cmp, ast.Compare) and len(cmp.ops) == 1 and isinstance(cmp.ops[0], ast.Eq))
    call = cmp.left
    require(isinstance(call, ast.Call) and isinstance(call.func, ast.Name) and not call.keywords and len(call.args) <= 8)
    try:
        args = [bounded(ast.literal_eval(arg)) for arg in call.args]
        expected = bounded(ast.literal_eval(cmp.comparators[0]))
    except (ValueError, TypeError, RecursionError) as error:
        raise UnsupportedProgram() from error
    return call.func.id, args, expected


def binary(op, left, right, *, inplace=False):
    # Bound sequence growth before allocation. String interpolation is outside
    # the language, since even a tiny format string could request a huge width.
    if isinstance(op, ast.Mod) and type(left) is str:
        raise UnsupportedProgram()
    if isinstance(op, ast.Mult):
        for seq, count in ((left, right), (right, left)):
            if type(seq) in (str, tuple, list) and type(count) in (int, bool):
                require(max(0, count) <= MAX_LENGTH and len(seq) * max(0, count) <= MAX_LENGTH)
    if isinstance(op, ast.Add) and type(left) in (str, tuple, list) and type(right) is type(left):
        require(len(left) + len(right) <= MAX_LENGTH)
    if inplace and type(left) is list:
        # List += and *= preserve aliases in Python.
        if isinstance(op, ast.Add):
            require(type(right) in (list, tuple, range, str) and len(left) + len(right) <= MAX_LENGTH)
            left.extend(right)
            return bounded(left)
        if isinstance(op, ast.Mult):
            left *= right
            return bounded(left)
    return bounded(BINARY[type(op)](left, right))


class _Return(Exception):
    def __init__(self, value):
        self.value = value


class Machine:
    def __init__(self, fn, args, deadline):
        names = [a.arg for a in fn.args.args]
        if len(args) != len(names):
            raise TypeError()
        self.values = dict(zip(names, args))
        self.steps = 3000
        self.deadline = deadline

    def tick(self):
        self.steps -= 1
        require(self.steps >= 0 and monotonic() < self.deadline)

    def expr(self, n):
        self.tick()
        if isinstance(n, ast.Constant):
            return bounded(n.value)
        if isinstance(n, ast.Name):
            if n.id not in self.values:
                raise NameError()
            return self.values[n.id]
        if isinstance(n, (ast.List, ast.Tuple)):
            items = [self.expr(x) for x in n.elts]
            return bounded(items if isinstance(n, ast.List) else tuple(items))
        if isinstance(n, ast.Subscript):
            return bounded(self.expr(n.value)[self.expr(n.slice)])
        if isinstance(n, ast.UnaryOp):
            return bounded(UNARY[type(n.op)](self.expr(n.operand)))
        if isinstance(n, ast.BinOp):
            return binary(n.op, self.expr(n.left), self.expr(n.right))
        if isinstance(n, ast.Compare):
            value = self.expr(n.left)
            for op, part in zip(n.ops, n.comparators):
                other = self.expr(part)
                if not COMPARE[type(op)](value, other):
                    return False
                value = other
            return True
        if isinstance(n, ast.IfExp):
            return self.expr(n.body if self.expr(n.test) else n.orelse)
        if isinstance(n, ast.BoolOp):
            for part in n.values:
                value = self.expr(part)
                if bool(value) == isinstance(n.op, ast.Or):
                    break
            return value
        if isinstance(n, ast.Call):
            if isinstance(n.func, ast.Attribute):
                target = self.expr(n.func.value)
                item = self.expr(n.args[0])
                require(type(target) is list and len(target) < MAX_LENGTH
                        and type(item) in (int, bool, float, str, type(None)))
                target.append(item)
                return None
            args = [self.expr(arg) for arg in n.args]
            return bounded(BUILTINS[n.func.id](*args))
        raise UnsupportedProgram()

    def block(self, statements):
        for n in statements:
            self.tick()
            if isinstance(n, ast.Return):
                raise _Return(self.expr(n.value) if n.value is not None else None)
            if isinstance(n, ast.Assign):
                self.values[n.targets[0].id] = self.expr(n.value)
            elif isinstance(n, ast.AugAssign):
                name = n.target.id
                if name not in self.values:
                    raise NameError()
                self.values[name] = binary(n.op, self.values[name], self.expr(n.value), inplace=True)
            elif isinstance(n, ast.If):
                self.block(n.body if self.expr(n.test) else n.orelse)
            elif isinstance(n, ast.For):
                for item in self.expr(n.iter):
                    self.tick()
                    self.values[n.target.id] = item
                    self.block(n.body)
                self.block(n.orelse)
            elif isinstance(n, ast.Expr):
                self.expr(n.value)
            elif not isinstance(n, ast.Pass):
                raise UnsupportedProgram()


def evaluate_function(fn, args, deadline):
    """Run one parsed function with isolated, bounded literal arguments."""
    isolated = [bounded(value.copy() if type(value) is list else value) for value in args]
    body = fn.body[1:] if ast.get_docstring(fn, clean=False) is not None else fn.body
    try:
        Machine(fn, isolated, deadline).block(body)
    except _Return as returned:
        return returned.value
    return None


def run_tests(source, tests):
    require(0 < len(tests) <= MAX_TESTS)
    deadline = monotonic() + 8
    try:
        fn = function(source)
    except SyntaxError:
        fn = None
    failures = []
    for test in tests:
        name, args, expected = test_case(test)
        reason = None
        try:
            if fn is None:
                raise SyntaxError()
            if fn.name != name:
                raise NameError()
            value = evaluate_function(fn, args, deadline)
            if value != expected:
                reason = "AssertionError"
        except UnsupportedProgram:
            raise
        except (ArithmeticError, IndexError, TypeError, ValueError, NameError, SyntaxError) as error:
            reason = type(error).__name__
        if reason:
            failures.append({"test": test, "error": reason})
    return {"type": "tests", "passed": len(tests) - len(failures), "total": len(tests), "failures": failures}
