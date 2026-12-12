"""Grade curated tasks with the same trust boundary as coursework."""

import ast

from fastapi import HTTPException

from .integrations import coursework_cpython, coursework_runner


# The public examples and private edge cases are trusted catalog data.
PRIVATE = {
    "find_min": [("[-3, -8, -1]", "-8"), ("[4, 4, 2]", "2")],
    "count_of": [("[], 3", "0"), ("[0, 0, 0], 0", "3")],
    "binary_search": [("[], 3", "-1"), ("[-2, 1, 3], -2", "0"), ("[2, 4], 4", "1")],
    "bubble_sort_desc": [("[]", "[]"), ("[-2, 1, 0, 1]", "[1, 1, 0, -2]")],
    "kth_smallest": [("[3, -2, 3, 4], 2", "3"), ("[1], 1", "1")],
    "digit_sum": [("0", "0"), ("90081", "18")],
    "move_zeros": [("[]", "[]"), ("[0, -3, 0, 1, 0]", "[-3, 1, 0, 0, 0]")],
    "is_balanced": [("'('", "False"), ("']'", "False"), ("'{}[]()'", "True")],
    "last_card": [("5", "2"), ("8", "8")],
    "count_words": [("''", "{}"), ("' A   a b '", "{'a': 2, 'b': 1}")],
    "common_friends": [("[], ['f']", "[]"), ("['c', 'a', 'b'], ['c', 'a', 'a']", "['a', 'c']")],
    "grade_plus": [("95", "'S'"), ("70", "'C'"), ("69.9", "'F'")],
    "subject_average": [("{}, 0", "0"), ("{'a':[1], 'b':[2], 'c':[2]}, 0", "1.7"),
                        ("{'a':[10, 95]}, 1", "95.0")],
    "ranking": [("{}", "[]"), ("{'a':[50,80], 'b':[65], 'c':[90,20]}", "['a', 'b', 'c']")],
    "parse_command": [("'  DONE   a   b  '", "('done', 'a   b')"), ("' CLEAR '", "('clear', '')")],
    "run_todo_clear": [("['add x','clear','clear','undo']", "['x']"),
                       ("['add A','done A','clear','undo']", "['A']"),
                       ("['add X','clear','add Y','undo']", "[]")],
    "total_with_coupon": [("{'a':5000}, ['a','a']", "9000"), ("{'a':500}, ['x','a']", "500"),
                          ("{}, ['x']", "0")],
    "wait_times": [("[]", "[]"), ("[0, 5, 3, 2]", "[0, 0, 5, 8]")],
    "two_baristas": [("[]", "[]"), ("[3, 3, 7, 1, 2]", "[3, 3, 10, 4, 6]")],
    "count_open": [("['S']", "1"), ("['.#.', 'E##', '#S.']", "5")],
    "reachable_count": [("['S#.', '.#E']", "2"), ("['S.E', '...']", "6")],
    "farthest": [("['S#.', '.#E']", "1"), ("['S#.', '...', '.#.']", "4")],
}


def task_tests(task):
    tests = [f"assert {x['call']} == {x['expected']}" for x in task["examples"]]
    function = task["examples"][0]["call"].split("(")[0]
    return tests + [f"assert {function}({args}) == {value}" for args, value in PRIVATE[function]]


def rule_failure(name, tree):
    functions = [f for f in tree.body if isinstance(f, ast.FunctionDef) and f.name == name]
    if len(functions) != 1:
        return 1, f"{name} 함수를 하나 정의해 주세요."
    nodes = list(ast.walk(functions[0]))
    calls = {n.func.id for n in nodes if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
    attrs = {n.func.attr for n in nodes if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)}
    forbidden = {
        "find_min": {"min"}, "count_of": {"count"}, "binary_search": {"index"},
        "bubble_sort_desc": {"sort", "sorted"}, "kth_smallest": {"sort", "sorted"},
    }
    for n in ast.walk(tree):
        identifier = n.id if isinstance(n, ast.Name) else n.attr if isinstance(n, ast.Attribute) else None
        if identifier in forbidden.get(name, set()):
            return n.lineno, f"{identifier} 없이 직접 구현해 보세요."
        if name == "binary_search" and isinstance(n, ast.Compare) and any(
            isinstance(op, (ast.In, ast.NotIn)) for op in n.ops
        ):
            return n.lineno, "in 대신 범위를 절반씩 줄여 보세요."
    if name == "binary_search" and not any(isinstance(n, ast.While) for n in nodes):
        return functions[0].lineno, "while 반복으로 탐색 범위를 줄여 주세요."
    if name == "digit_sum" and name not in calls:
        return functions[0].lineno, "다음 자릿수는 digit_sum을 재귀 호출해 구해 보세요."
    if name == "last_card" and "popleft" not in attrs:
        return functions[0].lineno, "큐에서 popleft()로 맨 앞 카드를 꺼내세요."
    return None, ""


def grade_task(task, code, rubrics, level=1):
    name = task["examples"][0]["call"].split("(")[0]
    tests = task_tests(task)
    valid = False
    try:
        tree = coursework_runner.parse(code, coursework_runner.MAX_SOURCE)
        line, issue = rule_failure(name, tree)
        valid = any(isinstance(n, ast.FunctionDef) and n.name == name for n in tree.body)
    except SyntaxError as error:
        line, issue = error.lineno, "문법과 들여쓰기를 확인해 주세요."
    except coursework_runner.UnsupportedProgram:
        line, issue = None, "코드 길이나 복잡도를 줄여 주세요."

    results = []
    passed_count = 0
    if valid:
        grader = coursework_cpython if coursework_cpython.enabled() else coursework_runner
        try:
            evidence = grader.run_tests(code, tests)
        except coursework_cpython.RunnerUnavailable as exc:
            raise HTTPException(503, "실행 서버에 연결할 수 없어요. 잠시 뒤 다시 제출해 주세요.") from exc
        except coursework_runner.UnsupportedProgram as exc:
            raise HTTPException(503, "현재 실행 환경에서 지원하지 않는 코드예요. 실행 서버 연결이 필요해요.") from exc
        passed_count = evidence["passed"]
        failures = {item["test"]: item["error"] for item in evidence["failures"]}
        for idx, test in enumerate(tests):
            error = failures.get(f"테스트 {idx + 1}", failures.get(test))
            if idx < len(task["examples"]):
                result = task["examples"][idx]
                results.append({**result, "hidden": False, "ok": not error, "got": error or result["expected"]})
            else:
                results.append({"hidden": True, "ok": not error,
                                "call": f"비공개 테스트 {idx - len(task['examples']) + 1}"})

    tests_ok = passed_count == len(tests)
    passed = tests_ok and not issue
    message = issue or ("모든 테스트를 통과했어요." if passed else "실패한 입력에서 반환값을 확인해 보세요.")
    criteria = task_criteria(rubrics, level, results, code, issue)
    return {
        "passed": passed, "message": message, "results": results, "passed_count": passed_count,
        "total": len(tests), "output": "", "line": line, "concept": task["title"],
        "grade_detail": {
            "score": sum(c["points"] for c in criteria), "criteria": criteria,
            "verdict": "정답" if passed else "의도와 다름" if tests_ok else "오류",
            "wrong_lines": [{"line": line, "reason": issue}] if issue else [],
            "better_approach": "" if passed else issue or "예시와 다른 경계 입력에서도 같은 규칙이 적용되는지 확인하세요.",
            "missing_concepts": [] if passed else [task["title"]],
            "requirements": [{"text": task["desc"], "met": passed}],
        },
    }


def task_criteria(rubrics, level, results, code, issue):
    label = ("초급", "중급", "고급")[level - 1]
    rubric = next((r for r in reversed(rubrics) if r["level"] == label), None)
    weights = rubric["criteria"] if rubric else [{"item": "테스트 통과", "points": 100}]
    criteria = []
    for row in weights:
        item = row["item"]
        relevant = results
        if "예외" in item:
            relevant = [x for x in results if x["hidden"]]
        elif "예시" in item:
            relevant = [x for x in results if not x["hidden"]]
        count = sum(x["ok"] for x in relevant)
        total = len(relevant)
        points = round(row["points"] * count / total) if total else 0
        reason = f"자동 테스트 {count}/{total}개 통과 기준" if total else issue or "적용할 테스트가 없어요."
        if "방법" in item and issue:
            points, reason = 0, issue
        if ("구조" in item or "읽기" in item or "설계" in item) and total:
            if any(len(line) > 100 or ";" in line for line in code.splitlines() if not line.lstrip().startswith("#")):
                points, reason = 0, "100자를 넘거나 여러 문장을 포함한 줄을 나눠 주세요."
        criteria.append({"item": item, "points": points, "max_points": row["points"], "reason": reason})
    if issue and sum(row["points"] for row in criteria) == 100:
        row = max(criteria, key=lambda c: c["points"])
        row.update(points=0, reason=issue)
    return criteria
