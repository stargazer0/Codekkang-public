import re
from typing import Dict, Any, List

def get_step_hint(problem: Dict[str, Any], attempt_count: int, error_info: Dict[str, Any] = None) -> Dict[str, Any]:
    """
    Returns step-by-step hint based on attempt count or error info.
    - 1st attempt failure: direction & concept reminder with line number
    - 2nd+ attempt failure: concrete syntax skeleton template
    """
    line_str = f"{error_info['line']}번째 줄: " if error_info and error_info.get("line") else ""
    concept_str = f"[{error_info['concept']}] " if error_info and error_info.get("concept") else ""

    if attempt_count <= 1:
        hint_text = problem.get("hint_1", "문제의 조건과 C언어 기본 문법 규칙(세미콜론, 중괄호, 서식 지정자)을 다시 한번 차근차근 확인해보세요.")
        return {
            "level": 1,
            "title": "1단계 힌트: 방향 잡기",
            "message": f"{line_str}{concept_str}{hint_text}",
            "scaffold": "정답을 바로 보기 전에, 위 힌트를 참고해서 한 번 더 수정해볼까요?"
        }
    else:
        hint_text = problem.get("hint_2", "구체적인 문법 형태를 참고해보세요.")
        return {
            "level": 2,
            "title": "2단계 힌트: 문법 구조 템플릿",
            "message": f"{line_str}{concept_str}{hint_text}",
            "scaffold": "거의 다 왔어요! 형태에 맞춰 빈칸이나 오타를 수정하면 정답입니다."
        }

def analyze_clean_code(code: str) -> Dict[str, Any]:
    """
    Inspects user's C code and suggests safer, cleaner C idioms:
    - gets() -> fgets() (버퍼 오버플로 방지)
    - strlen() in for-condition -> 길이를 한 번만 계산
    - x = x + 1 -> x++ / x += n (복합 대입 연산자)
    - == true / == 1 비교 단순화
    - 반복되는 숫자(매직 넘버) -> #define 상수
    """
    lines = code.split("\n")
    suggestions: List[Dict[str, Any]] = []

    # 1. gets() 사용 → fgets()
    for idx, line in enumerate(lines, 1):
        if re.search(r'\bgets\s*\(', line):
            suggestions.append({
                "type": "fgets",
                "concept": "안전한 입력 함수 fgets()",
                "line": idx,
                "target_snippet": line.strip(),
                "step_1_guide": f"{idx}번 줄의 `gets()`는 입력 길이를 검사하지 않아 **버퍼 오버플로** 위험이 있어 C11에서 삭제된 함수예요. 배열 크기를 함께 넘기는 **fgets()**를 써주세요.",
                "step_2_template": 'fgets(배열이름, sizeof(배열이름), stdin);',
                "example_before": line.strip(),
                "example_after": 'char name[20];\nfgets(name, sizeof(name), stdin);'
            })
            break

    # 2. for 조건식 안의 strlen() → 길이를 미리 계산
    for idx, line in enumerate(lines, 1):
        m = re.search(r'for\s*\(.*;\s*\w+\s*<=?\s*strlen\s*\(\s*(\w+)\s*\)', line)
        if m:
            arr = m.group(1)
            suggestions.append({
                "type": "strlen_loop",
                "concept": "반복문 조건의 strlen() 최적화",
                "line": idx,
                "target_snippet": line.strip(),
                "step_1_guide": f"{idx}번 줄의 for문은 한 바퀴 돌 때마다 `strlen({arr})`로 문자열 길이를 처음부터 다시 세요. 길이를 **변수에 한 번만** 저장해두면 훨씬 효율적이에요.",
                "step_2_template": f'int len = (int)strlen({arr});\nfor (int i = 0; i < len; i++) {{ ... }}',
                "example_before": line.strip(),
                "example_after": f'int len = (int)strlen({arr});\nfor (int i = 0; i < len; i++) {{'
            })
            break

    # 3. x = x + n → x += n / x++
    for idx, line in enumerate(lines, 1):
        m = re.search(r'\b(\w+)\s*=\s*\1\s*([+\-*/])\s*(\w+)\s*;', line)
        if m:
            var, op, val = m.groups()
            after = f"{var}++;" if op == "+" and val == "1" else f"{var}--;" if op == "-" and val == "1" else f"{var} {op}= {val};"
            suggestions.append({
                "type": "compound_assign",
                "concept": "복합 대입 연산자 (+=, ++)",
                "line": idx,
                "target_snippet": line.strip(),
                "step_1_guide": f"{idx}번 줄처럼 변수 이름을 두 번 쓰는 대신, C언어의 **복합 대입 연산자**(`+=`, `-=`)나 **증감 연산자**(`++`, `--`)를 쓰면 더 짧고 실수도 줄어요.",
                "step_2_template": '변수 += 값;   // 1씩 늘릴 때는 변수++;',
                "example_before": line.strip(),
                "example_after": after
            })
            break

    # 4. == true / == 1 비교
    for idx, line in enumerate(lines, 1):
        m = re.search(r'if\s*\(\s*(\w+)\s*==\s*(true|1)\s*\)', line)
        if m:
            suggestions.append({
                "type": "boolean_simplify",
                "concept": "참/거짓 조건문 단순화",
                "line": idx,
                "target_snippet": line.strip(),
                "step_1_guide": f"{idx}번 줄의 `== {m.group(2)}`는 불필요할 수 있어요! C언어의 조건식은 0이 아니면 참이므로 변수 이름만 써도 충분합니다.",
                "step_2_template": 'if (is_valid) { ... }   // is_valid == true 대신',
                "example_before": line.strip(),
                "example_after": line.replace(m.group(0), f"if ({m.group(1)})").strip()
            })
            break

    # 5. 같은 숫자가 3번 이상 반복 → #define 상수
    if "#define" not in code:
        body = re.sub(r'"(?:\\.|[^"\\])*"', '""', code)  # 문자열 안의 숫자는 제외
        counts: Dict[str, int] = {}
        for num in re.findall(r'(?<![\w.])(\d{2,})(?![\w.])', body):
            counts[num] = counts.get(num, 0) + 1
        magic = next((n for n, c in counts.items() if c >= 3), None)
        if magic:
            idx = next(i for i, l in enumerate(lines, 1) if re.search(rf'(?<![\w.]){magic}(?![\w.])', l))
            suggestions.append({
                "type": "magic_number",
                "concept": "매직 넘버 → #define 상수",
                "line": idx,
                "target_snippet": f"숫자 {magic}이(가) 여러 번 반복됨",
                "step_1_guide": f"숫자 `{magic}`이(가) 코드 여러 곳에 반복해서 나와요. 의미 있는 이름의 **상수(#define)**로 만들면 값을 바꿀 때 한 곳만 고치면 돼요.",
                "step_2_template": '#define 상수이름 값   // 예: #define SIZE 10',
                "example_before": f"int arr[{magic}];\nfor (int i = 0; i < {magic}; i++)",
                "example_after": f"#define SIZE {magic}\nint arr[SIZE];\nfor (int i = 0; i < SIZE; i++)"
            })

    if not suggestions:
        return {
            "has_suggestion": False,
            "message": "와우! 이미 깔끔하고 안전한 C언어 문법 규칙을 잘 지켜 작성하셨습니다. 👏 멋져요!"
        }

    return {
        "has_suggestion": True,
        "suggestion": suggestions[0],
        "message": "코드가 성공적으로 동작했습니다! 여기에 더해 한층 더 깔끔하고 안전한 C 코드로 리팩토링할 수 있는 포인트가 있어요."
    }
