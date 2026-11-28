"""
개념 단어장: 영단어장처럼 '명령어·함수 = 뜻(개념)'을 한 장씩 외운다.

- meaning: 단어장 앞면 뒤에 오는 한 줄 뜻
- concept: 왜/언제 쓰는지 설명 (설계 관점)
- example / output: 짧은 예제와 실행 결과
라이트너(Leitner) 상자 방식: 알았어요 → 다음 상자, 몰라요 → 1번 상자로. 3번 상자에 들어가면 '외운 단어'.
"""
import hashlib
import random
from typing import Dict, Any, List, Optional

CATEGORIES: Dict[str, str] = {
    "basic": "기본 함수",
    "control": "흐름 제어",
    "list": "리스트",
    "string": "문자열",
    "dict": "딕셔너리·집합",
    "concept": "설계 개념",
}

WORDS: List[Dict[str, Any]] = [
    # 기본 함수
    {"id": "print", "term": "print()", "cat": "basic", "meaning": "값을 화면에 출력한다",
     "concept": "프로그램이 지금 무엇을 하고 있는지 눈으로 확인하는 가장 기본 도구예요. 여러 값을 쉼표로 넘기면 띄어쓰기로 이어서 출력해요.",
     "example": 'print("점수:", 90)', "output": "점수: 90"},
    {"id": "len", "term": "len()", "cat": "basic", "meaning": "길이(원소 개수)를 센다",
     "concept": "리스트·문자열·딕셔너리 등 '모음'의 크기를 알려줘요. 반복 횟수나 마지막 인덱스(len-1)를 정할 때 자주 써요.",
     "example": 'print(len([3, 1, 4]))', "output": "3"},
    {"id": "range", "term": "range()", "cat": "basic", "meaning": "연속된 정수 범위를 만든다",
     "concept": "range(시작, 끝, 간격)에서 끝 숫자는 포함되지 않아요. for문과 함께 '몇 번 반복'을 표현할 때 써요.",
     "example": 'print(list(range(1, 6, 2)))', "output": "[1, 3, 5]"},
    {"id": "type", "term": "type()", "cat": "basic", "meaning": "값의 자료형을 알려준다",
     "concept": "값이 숫자(int), 글자(str), 리스트(list) 중 무엇인지 확인할 때 써요. 자료형이 헷갈리는 버그를 잡을 때 유용해요.",
     "example": 'print(type("7"), type(7))', "output": "<class 'str'> <class 'int'>"},
    {"id": "int", "term": "int()", "cat": "basic", "meaning": "정수로 바꾼다",
     "concept": "글자 \"42\"를 계산 가능한 숫자 42로 바꾸거나, 실수의 소수점 아래를 버릴 때 써요.",
     "example": 'print(int("42") + 1, int(3.9))', "output": "43 3"},
    {"id": "str", "term": "str()", "cat": "basic", "meaning": "문자열로 바꾼다",
     "concept": "숫자를 글자와 이어 붙이려면 먼저 글자로 바꿔야 해요. \"점수\" + 90 은 오류, \"점수\" + str(90) 은 OK.",
     "example": 'print("Lv." + str(3))', "output": "Lv.3"},
    {"id": "sum_max_min", "term": "sum() / max() / min()", "cat": "basic", "meaning": "합계 / 최댓값 / 최솟값",
     "concept": "숫자 모음의 통계를 한 번에 구해요. 직접 for문으로 구하는 원리를 알고 나면 이 함수로 짧게 쓰면 돼요.",
     "example": 'nums = [4, 9, 2]\nprint(sum(nums), max(nums), min(nums))', "output": "15 9 2"},
    {"id": "sorted", "term": "sorted()", "cat": "basic", "meaning": "정렬된 새 리스트를 돌려준다",
     "concept": "원본은 그대로 두고 정렬된 복사본을 만들어요. reverse=True면 내림차순, key=함수로 정렬 기준을 정할 수 있어요.",
     "example": 'print(sorted([3, 1, 2], reverse=True))', "output": "[3, 2, 1]"},
    {"id": "enumerate", "term": "enumerate()", "cat": "basic", "meaning": "번호와 값을 함께 꺼낸다",
     "concept": "for문에서 '몇 번째인지'와 '값'이 동시에 필요할 때 써요. 인덱스를 직접 관리하는 실수를 줄여줘요.",
     "example": 'for i, name in enumerate(["가", "나"]):\n    print(i, name)', "output": "0 가\n1 나"},
    {"id": "zip", "term": "zip()", "cat": "basic", "meaning": "여러 모음을 짝지어 묶는다",
     "concept": "이름 목록과 점수 목록처럼 같은 순서로 대응되는 데이터를 한 쌍씩 같이 돌릴 때 써요.",
     "example": 'for n, s in zip(["A", "B"], [90, 80]):\n    print(n, s)', "output": "A 90\nB 80"},
    {"id": "abs_round", "term": "abs() / round()", "cat": "basic", "meaning": "절댓값 / 반올림",
     "concept": "abs는 거리·차이처럼 부호가 필요 없는 값을, round(값, 자릿수)는 평균 같은 소수를 보기 좋게 만들 때 써요.",
     "example": 'print(abs(-5), round(3.14159, 2))', "output": "5 3.14"},

    # 흐름 제어
    {"id": "if", "term": "if / elif / else", "cat": "control", "meaning": "조건에 따라 갈 길을 나눈다",
     "concept": "흐름도의 마름모(판단)에 해당해요. 위에서부터 처음으로 참인 조건 한 곳만 실행돼요.",
     "example": 'score = 85\nif score >= 90:\n    print("A")\nelif score >= 80:\n    print("B")\nelse:\n    print("C")', "output": "B"},
    {"id": "for", "term": "for", "cat": "control", "meaning": "모음의 원소를 하나씩 꺼내 반복한다",
     "concept": "반복 횟수나 대상이 정해져 있을 때 써요. '리스트의 모든 학생에 대해…'처럼 읽으면 돼요.",
     "example": 'for x in [1, 2, 3]:\n    print(x * 10)', "output": "10\n20\n30"},
    {"id": "while", "term": "while", "cat": "control", "meaning": "조건이 참인 동안 계속 반복한다",
     "concept": "언제 끝날지 미리 모를 때 써요. 반드시 조건이 언젠가 거짓이 되도록 값을 바꿔줘야 무한 루프를 피해요.",
     "example": 'n = 3\nwhile n > 0:\n    print(n)\n    n -= 1', "output": "3\n2\n1"},
    {"id": "break_continue", "term": "break / continue", "cat": "control", "meaning": "반복 탈출 / 이번 회차 건너뛰기",
     "concept": "break는 원하는 것을 찾았을 때 반복을 즉시 끝내고, continue는 이번 원소만 건너뛰고 다음으로 넘어가요.",
     "example": 'for x in range(10):\n    if x == 3:\n        break\n    print(x)', "output": "0\n1\n2"},
    {"id": "def", "term": "def", "cat": "control", "meaning": "함수(기능 묶음)를 만든다",
     "concept": "반복되는 작업에 이름을 붙여 묶어요. 설계에서 '한 함수 = 한 가지 책임'으로 나누면 코드가 읽기 쉬워져요.",
     "example": 'def greet(name):\n    return "안녕, " + name\nprint(greet("파이"))', "output": "안녕, 파이"},
    {"id": "return", "term": "return", "cat": "control", "meaning": "함수의 결과값을 돌려준다",
     "concept": "print는 화면에 보여줄 뿐이고, return은 값을 호출한 곳으로 돌려줘서 다른 계산에 다시 쓸 수 있게 해요.",
     "example": 'def double(x):\n    return x * 2\nprint(double(4) + 1)', "output": "9"},
    {"id": "in", "term": "in", "cat": "control", "meaning": "포함되어 있는지 검사한다",
     "concept": "리스트는 처음부터 하나씩 찾아서(느림), 집합·딕셔너리는 해시로 바로 찾아서(빠름) 결과를 알려줘요.",
     "example": 'print("b" in ["a", "b"], 5 in {1, 2})', "output": "True False"},
    {"id": "try", "term": "try / except", "cat": "control", "meaning": "오류가 나도 멈추지 않게 대비한다",
     "concept": "실패할 수 있는 작업(숫자 변환, 0 나누기)을 감싸서, 오류가 나면 except 쪽 대안 흐름으로 보내요.",
     "example": 'try:\n    print(10 / 0)\nexcept ZeroDivisionError:\n    print("0으로 못 나눠요")', "output": "0으로 못 나눠요"},

    # 리스트
    {"id": "list_index", "term": "리스트[인덱스]", "cat": "list", "meaning": "위치 번호로 원소를 꺼낸다",
     "concept": "인덱스는 0부터 시작해요. -1은 맨 뒤 원소예요. 번호로 바로 꺼내므로 아주 빨라요(O(1)).",
     "example": 'a = [10, 20, 30]\nprint(a[0], a[-1])', "output": "10 30"},
    {"id": "slice", "term": "슬라이싱 [a:b]", "cat": "list", "meaning": "일부 구간을 잘라낸다",
     "concept": "a번부터 b-1번까지 잘라 새 리스트를 만들어요. [::-1]은 뒤집기예요. 문자열에도 똑같이 써요.",
     "example": 'a = [1, 2, 3, 4, 5]\nprint(a[1:4], a[::-1])', "output": "[2, 3, 4] [5, 4, 3, 2, 1]"},
    {"id": "append", "term": ".append()", "cat": "list", "meaning": "리스트 맨 뒤에 추가한다",
     "concept": "결과를 모을 때 빈 리스트를 만들고 하나씩 append해요. 스택의 push와 같은 동작이에요.",
     "example": 'a = []\na.append(1)\na.append(2)\nprint(a)', "output": "[1, 2]"},
    {"id": "pop", "term": ".pop()", "cat": "list", "meaning": "원소를 꺼내면서 지운다",
     "concept": "pop()은 맨 뒤(스택의 pop), pop(0)은 맨 앞을 꺼내요. 맨 앞 꺼내기는 느려서 큐에는 deque를 써요.",
     "example": 'a = [1, 2, 3]\nprint(a.pop(), a)', "output": "3 [1, 2]"},
    {"id": "insert_remove", "term": ".insert() / .remove()", "cat": "list", "meaning": "중간에 끼워넣기 / 값으로 지우기",
     "concept": "insert(위치, 값)은 뒤 원소를 한 칸씩 밀고, remove(값)은 처음 만나는 그 값을 지워요. 둘 다 리스트가 길면 느려요.",
     "example": 'a = [1, 3]\na.insert(1, 2)\na.remove(3)\nprint(a)', "output": "[1, 2]"},
    {"id": "sort", "term": ".sort()", "cat": "list", "meaning": "리스트 자체를 정렬한다",
     "concept": "sorted()와 달리 원본을 바꾸고 None을 돌려줘요. a = a.sort()라고 쓰면 a가 None이 되는 실수에 주의!",
     "example": 'a = [3, 1, 2]\na.sort()\nprint(a)', "output": "[1, 2, 3]"},
    {"id": "comprehension", "term": "리스트 컴프리헨션", "cat": "list", "meaning": "for문으로 리스트를 한 줄에 만든다",
     "concept": "[식 for 원소 in 모음 if 조건] 형태예요. '변환'과 '걸러내기'를 짧게 표현해요.",
     "example": 'print([x * x for x in range(5) if x % 2 == 0])', "output": "[0, 4, 16]"},

    # 문자열
    {"id": "fstring", "term": "f-string", "cat": "string", "meaning": "문자열 안에 값을 끼워 넣는다",
     "concept": "f\"...{변수}...\"처럼 중괄호 안에 변수나 계산식을 넣어요. 숫자를 str()로 바꿀 필요가 없어요.",
     "example": 'name, lv = "파이", 3\nprint(f"{name}님 Lv.{lv + 1}")', "output": "파이님 Lv.4"},
    {"id": "split", "term": ".split()", "cat": "string", "meaning": "문자열을 쪼개 리스트로 만든다",
     "concept": "기준 글자를 넘기면 그걸로 나누고, 아무것도 안 넘기면 공백으로 나눠요. 입력 데이터를 파싱할 때 필수예요.",
     "example": 'print("a,b,c".split(","))', "output": "['a', 'b', 'c']"},
    {"id": "join", "term": ".join()", "cat": "string", "meaning": "리스트를 하나의 문자열로 잇는다",
     "concept": "split의 반대예요. \"구분자\".join(리스트) 순서로 써요. 리스트 원소는 모두 문자열이어야 해요.",
     "example": 'print("-".join(["2026", "11", "24"]))', "output": "2026-11-24"},
    {"id": "strip_replace", "term": ".strip() / .replace()", "cat": "string", "meaning": "양끝 공백 제거 / 글자 바꾸기",
     "concept": "사용자 입력은 앞뒤 공백이 섞이기 쉬워서 strip으로 정리해요. replace(찾을 것, 바꿀 것)는 모든 곳을 바꿔요.",
     "example": 'print("  hi  ".strip().replace("h", "H"))', "output": "Hi"},
    {"id": "upper_lower", "term": ".upper() / .lower()", "cat": "string", "meaning": "대문자로 / 소문자로",
     "concept": "대소문자 구분 없이 비교하고 싶을 때 둘 다 lower()로 맞춘 다음 비교해요.",
     "example": 'print("Py".upper(), "Py".lower())', "output": "PY py"},

    # 딕셔너리·집합
    {"id": "dict", "term": "딕셔너리 {키: 값}", "cat": "dict", "meaning": "이름표(키)로 값을 찾는 사전",
     "concept": "해시 테이블이라 키로 바로 찾아요(평균 O(1)). '학생 이름 → 점수'처럼 대응 관계를 저장할 때 써요.",
     "example": 'score = {"민지": 90}\nscore["철수"] = 80\nprint(score["철수"])', "output": "80"},
    {"id": "get", "term": ".get()", "cat": "dict", "meaning": "키가 없으면 기본값을 돌려준다",
     "concept": "d[키]는 없는 키면 KeyError지만 d.get(키, 기본값)은 안전해요. 개수 세기 d[k] = d.get(k, 0) + 1 패턴이 유명해요.",
     "example": 'd = {"a": 1}\nprint(d.get("b", 0))', "output": "0"},
    {"id": "items", "term": ".items() / .keys() / .values()", "cat": "dict", "meaning": "키-값 쌍 / 키들 / 값들",
     "concept": "딕셔너리를 for문으로 돌 때 무엇이 필요한지에 따라 골라 써요. items()는 (키, 값)을 한 번에 꺼내요.",
     "example": 'for k, v in {"a": 1, "b": 2}.items():\n    print(k, v)', "output": "a 1\nb 2"},
    {"id": "set", "term": "집합 set()", "cat": "dict", "meaning": "중복 없는 모음",
     "concept": "같은 값을 한 번만 저장하고 순서가 없어요. 중복 제거, 포함 여부 검사, 교집합(&)·합집합(|)에 써요.",
     "example": 'print(sorted(set([3, 1, 3, 2, 1])))', "output": "[1, 2, 3]"},

    # 설계 개념
    {"id": "algorithm", "term": "알고리즘", "cat": "concept", "meaning": "문제를 푸는 정확한 단계의 순서",
     "concept": "요리 레시피처럼 입력 → 단계별 처리 → 출력이 명확해야 해요. 같은 문제도 알고리즘에 따라 속도가 크게 달라요.",
     "example": "# 최댓값 찾기 알고리즘\n# 1) 첫 값을 최댓값으로 둔다\n# 2) 나머지를 하나씩 비교해 더 크면 바꾼다", "output": ""},
    {"id": "bigo", "term": "시간 복잡도 O( )", "cat": "concept", "meaning": "데이터가 늘 때 걸리는 시간의 증가 정도",
     "concept": "O(1)은 항상 일정, O(n)은 데이터에 비례, O(log n)은 반씩 줄여 아주 빠름, O(n²)은 이중 반복이라 급격히 느려져요.",
     "example": "# n = 1,000,000일 때 대략\n# O(log n) ≈ 20번, O(n) = 100만 번, O(n²) = 1조 번", "output": ""},
    {"id": "data_structure", "term": "자료구조", "cat": "concept", "meaning": "데이터를 담고 꺼내는 방식(그릇)",
     "concept": "무엇을 자주 하는지(맨 뒤에 넣기? 이름으로 찾기? 먼저 온 것부터 꺼내기?)에 맞춰 그릇을 고르는 게 설계의 시작이에요.",
     "example": "# 순서 → 리스트, 마지막 것부터 → 스택\n# 먼저 온 것부터 → 큐, 이름으로 찾기 → 딕셔너리", "output": ""},
    {"id": "recursion", "term": "재귀", "cat": "concept", "meaning": "함수가 자기 자신을 다시 부르는 것",
     "concept": "큰 문제를 같은 모양의 작은 문제로 쪼개요. 반드시 더 쪼개지 않고 바로 답하는 종료 조건(base case)이 있어야 해요.",
     "example": 'def fact(n):\n    if n <= 1:\n        return 1\n    return n * fact(n - 1)\nprint(fact(5))', "output": "120"},
    {"id": "flowchart", "term": "흐름도(순서도)", "cat": "concept", "meaning": "처리 순서를 도형으로 그린 설계도",
     "concept": "타원=시작/끝, 평행사변형=입력/출력, 사각형=처리, 마름모=판단이에요. 코드를 쓰기 전에 흐름부터 그리면 막힘이 줄어요.",
     "example": "시작 → 점수 입력 → [점수 ≥ 60?] → 예: 합격 출력 / 아니오: 불합격 출력 → 끝", "output": ""},
    {"id": "decomposition", "term": "문제 분해", "cat": "concept", "meaning": "큰 기능을 작은 함수들로 나누기",
     "concept": "'성적 관리'를 입력 받기 / 평균 계산 / 등급 매기기 / 출력하기처럼 쪼개면 각 함수를 따로 만들고 테스트할 수 있어요.",
     "example": "def load(): ...\ndef average(scores): ...\ndef grade(avg): ...\ndef report(): ...", "output": ""},
]

WORDS_BY_ID: Dict[str, Dict[str, Any]] = {w["id"]: w for w in WORDS}

# 라이트너 상자: 상자 번호 → 다음 복습까지 날짜 수. 3번 상자 이상이면 '외운 단어'
BOX_INTERVAL_DAYS = {1: 0, 2: 1, 3: 3, 4: 7}
MASTERED_BOX = 3
MAX_BOX = 4


def vocab_quiz(word_id: str) -> Optional[Dict[str, Any]]:
    """단어 하나로 4지선다 퀴즈를 만든다 (뜻을 보고 명령어 고르기). 보기는 단어마다 항상 같다."""
    w = WORDS_BY_ID.get(word_id)
    if not w:
        return None
    rng = random.Random(int(hashlib.md5(word_id.encode()).hexdigest(), 16))
    same = [x for x in WORDS if x["cat"] == w["cat"] and x["id"] != word_id]
    others = [x for x in WORDS if x["cat"] != w["cat"]]
    pool = rng.sample(same, k=min(3, len(same)))
    if len(pool) < 3:
        pool += rng.sample(others, k=3 - len(pool))
    options = [x["term"] for x in pool] + [w["term"]]
    rng.shuffle(options)
    return {
        "question": f"다음 뜻에 맞는 것은? — \"{w['meaning']}\"",
        "options": options,
        "answer": options.index(w["term"]),
        "explain": f"{w['term']}: {w['concept']}",
        "concept": w["term"],
        # 예제 코드는 정답 명령어를 그대로 담고 있어서 문제에는 보여주지 않는다
        "code": "",
    }
