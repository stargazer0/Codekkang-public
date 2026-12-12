"""Validate learner-facing hints when issuing and reopening a frozen problem."""

import re


_DEFAULT = (
    "입력값과 원하는 결과를 나란히 적고, 한 가지 예를 손으로 풀어 보세요.",
    "여러 값을 묶어 둘지, 값을 하나씩 확인하면서 중간 결과만 기억할지 생각해 보세요.",
    "먼저 가장 단순한 입력을 처리한 뒤, 조건이 달라지는 경우를 하나씩 추가해 보세요.",
)
_CODE = re.compile(r"```|\bdef\s+\w+\s*\(|\b(?:assert|return)\s+\S|\bfor\s+\w+\s+in\s+"
                   r"|\b[a-zA-Z_]\w*\s*[-+*/]?=(?!=)|<[/!a-zA-Z][^>]*>|[\x00-\x08\x0b\x0c\x0e-\x1f]")


def safe_hints(raw, *, solution="", count=1):
    """Only expose short prose. Old/malformed slots use local guidance, never a new model call."""
    if count not in (1, 3):
        raise ValueError("Expected one function hint or three project hints.")
    hints = raw if isinstance(raw, list) else []
    private = set()
    for line in (solution or "").splitlines():
        code = line.split("#", 1)[0].strip()
        if code and not code.startswith("def "):
            private.add("".join(code.split()))
            if code.startswith("return "):
                expression = "".join(code[7:].split())
                if len(expression) >= 4 and not expression.isidentifier():
                    private.add(expression)
    result = []
    for index in range(count):
        value = hints[index] if index < len(hints) else None
        hint = " ".join(value.split()) if isinstance(value, str) and len(value) <= 1000 else ""
        compact = "".join(hint.split())
        if (not hint or hint in result or _CODE.search(hint)
                or any(line in compact for line in private)):
            hint = next(text for text in _DEFAULT[index:] + _DEFAULT[:index] if text not in result)
        result.append(hint)
    return result


def assignment_hints(snapshot):
    generation = snapshot.get("generation") or {}
    problem = snapshot.get("problem") or {}
    raw = problem.get("hints", generation.get("hints", snapshot.get("hints")))
    return safe_hints(raw, solution=snapshot.get("solution"))
