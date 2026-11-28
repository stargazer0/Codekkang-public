"""
가상 프로젝트 생성 모드 (Top-down 학습)

큰 그림 → 필요한 세부 지식 순서로 배운다.
1) 의뢰서: 누가 어떤 프로그램을 원하는지 + 완성 결과 미리보기
2) 설계도: 데이터(자료구조) · 함수(책임) · 흐름
3) 전체 코드: 직접 실행해볼 수 있는 완성본
4) 핵심 코드 카드: 막히면 개념 단어장 / 알고리즘 / 자료구조 레슨으로 바로 이동
5) 과제: 프로젝트를 고치고 늘리는 코드 과제 (자동 채점)

'생성'은 테마·난이도에 맞는 프로젝트를 프로젝트 은행에서 고르고, 의뢰인과 상황을 무작위로 붙여 만든다.
"""
import random
from typing import Dict, Any, List, Optional

THEMES: Dict[str, str] = {"school": "학교", "life": "생활", "shop": "가게", "game": "게임"}

PROJECTS: List[Dict[str, Any]] = [
    {
        "id": "proj_grades", "title": "우리 반 성적 리포트", "emoji": "📊", "theme": "school", "level": 1,
        "clients": ["2학년 3반 담임 선생님", "코딩 동아리 회장", "방과후 수학 교실 강사님"],
        "goal": "학생별 과목 점수를 받아 평균과 등급을 계산하고, 1등 학생을 알려주는 리포트 프로그램",
        "uses": ["딕셔너리", "리스트", "최댓값 찾기", "조건문"],
        "blueprint": {
            "data": [{"name": "scores", "type": "딕셔너리 {이름: [점수, ...]}", "desc": "학생 이름으로 점수 목록을 바로 찾는다"}],
            "functions": [
                {"name": "average(nums)", "role": "점수 목록의 평균 (소수 첫째 자리)", "io": "[92, 88, 95] → 91.7"},
                {"name": "grade(avg)", "role": "평균을 등급으로 바꾼다", "io": "91.7 → 'A'"},
                {"name": "top_student(scores)", "role": "평균이 가장 높은 학생 찾기", "io": "scores → '민지'"},
                {"name": "report(scores)", "role": "모든 결과를 화면에 출력", "io": "scores → (출력)"},
            ],
            "flow": ["점수 데이터 준비", "학생마다 평균 계산", "평균으로 등급 매기기", "최댓값 찾기로 1등 고르기", "리포트 출력"],
        },
        "code": "scores = {\n    \"민지\": [92, 88, 95],\n    \"철수\": [75, 80, 68],\n    \"영희\": [85, 91, 89],\n    \"하늘\": [60, 72, 58],\n}\n\n\ndef average(nums):\n    if not nums:\n        return 0\n    return round(sum(nums) / len(nums), 1)\n\n\ndef grade(avg):\n    if avg >= 90:\n        return \"A\"\n    elif avg >= 80:\n        return \"B\"\n    elif avg >= 70:\n        return \"C\"\n    return \"F\"\n\n\ndef top_student(scores):\n    best_name, best_avg = None, -1\n    for name, nums in scores.items():\n        avg = average(nums)\n        if avg > best_avg:\n            best_name, best_avg = name, avg\n    return best_name\n\n\ndef report(scores):\n    for name, nums in scores.items():\n        avg = average(nums)\n        print(f\"{name}: 평균 {avg} / 등급 {grade(avg)}\")\n    print(f\"1등: {top_student(scores)}\")\n\n\nreport(scores)\n",
        "core": [
            {"title": "이름으로 점수 묶기", "code": "scores = {\"민지\": [92, 88, 95], ...}",
             "explain": "학생 이름(키) → 점수 리스트(값). 이름으로 바로 찾고, items()로 모두 돌 수 있어요.",
             "links": [{"kind": "vocab", "id": "dict"}, {"kind": "lesson", "id": "ds_dict"}]},
            {"title": "평균 = 합계 ÷ 개수", "code": "round(sum(nums) / len(nums), 1)",
             "explain": "sum과 len으로 평균을 구하고 round로 소수 첫째 자리까지 남겨요. 빈 리스트는 0으로 나누기 오류가 나니 먼저 막아요.",
             "links": [{"kind": "vocab", "id": "sum_max_min"}, {"kind": "vocab", "id": "abs_round"}]},
            {"title": "위에서부터 첫 번째 참인 조건", "code": "if avg >= 90: ... elif avg >= 80: ...",
             "explain": "큰 기준부터 검사해야 해요. 순서를 거꾸로 쓰면 95점도 'C'가 될 수 있어요.",
             "links": [{"kind": "vocab", "id": "if"}]},
            {"title": "1등 = 최댓값 찾기", "code": "if avg > best_avg:\n    best_name, best_avg = name, avg",
             "explain": "지금까지의 최고 기록을 기억하면서 한 명씩 비교해요. 값과 함께 '누구인지'도 기억하는 게 포인트예요.",
             "links": [{"kind": "lesson", "id": "algo_max"}]},
        ],
        "tasks": [
            {"id": "tp_grades_s", "title": "S 등급 추가하기", "exp": 25,
             "desc": "평균 95점 이상이면 'S' 등급을 주도록 `grade_plus(avg)`를 만드세요. 나머지 기준(90 A / 80 B / 70 C / 그 외 F)은 원래와 같아요.",
             "starter": "def grade_plus(avg):\n    # 'S' 기준을 어디에 넣어야 할까요?\n    if avg >= 90:\n        return \"A\"\n    elif avg >= 80:\n        return \"B\"\n    elif avg >= 70:\n        return \"C\"\n    return \"F\"\n",
             "tests": [{"call": "grade_plus(97)", "expected": "S"}, {"call": "grade_plus(91.7)", "expected": "A"},
                       {"call": "grade_plus(95)", "expected": "S", "hidden": True}, {"call": "grade_plus(80)", "expected": "B", "hidden": True},
                       {"call": "grade_plus(69.9)", "expected": "F", "hidden": True}],
             "hints": ["가장 높은 기준을 가장 먼저 검사해야 해요. if avg >= 95 를 맨 위에 두고, 원래 if를 elif로 바꿔보세요.",
                       "if avg >= 95:\n    return \"S\"\nelif avg >= 90:\n    return \"A\"\n..."],
             "solution": "def grade_plus(avg):\n    if avg >= 95:\n        return 'S'\n    elif avg >= 90:\n        return 'A'\n    elif avg >= 80:\n        return 'B'\n    elif avg >= 70:\n        return 'C'\n    return 'F'\n"},
            {"id": "tp_grades_subject", "title": "과목별 평균 구하기", "exp": 30,
             "desc": "scores에서 **idx번째 과목**의 반 평균(소수 첫째 자리 반올림)을 돌려주는 `subject_average(scores, idx)`를 만드세요. 학생이 없으면 0을 돌려주세요.\n예: {\"a\": [90, 80], \"b\": [70, 60]}, 0 → 80.0",
             "starter": "def subject_average(scores, idx):\n    # 각 학생의 nums[idx]를 모아 평균을 구하세요\n    pass\n",
             "tests": [{"call": "subject_average({'a': [90, 80], 'b': [70, 60]}, 0)", "expected": 80.0},
                       {"call": "subject_average({'a': [90, 80], 'b': [70, 60]}, 1)", "expected": 70.0},
                       {"call": "subject_average({'x': [100, 0, 55]}, 2)", "expected": 55.0, "hidden": True},
                       {"call": "subject_average({}, 0)", "expected": 0, "hidden": True},
                       {"call": "subject_average({'a': [1], 'b': [2], 'c': [2]}, 0)", "expected": 1.7, "hidden": True}],
             "hints": ["for nums in scores.values(): 로 돌면서 nums[idx]를 새 리스트에 모은 뒤, 평균 공식을 쓰세요.",
                       "picked = [nums[idx] for nums in scores.values()]\nif not picked:\n    return 0\nreturn round(sum(picked) / len(picked), ___)"],
             "solution": "def subject_average(scores, idx):\n    picked = [nums[idx] for nums in scores.values()]\n    if not picked:\n        return 0\n    return round(sum(picked) / len(picked), 1)\n"},
            {"id": "tp_grades_rank", "title": "석차 목록 만들기", "exp": 35,
             "desc": "평균이 높은 순서로 학생 이름을 정렬한 리스트를 돌려주는 `ranking(scores)`를 만드세요. 평균이 같으면 이름 오름차순이에요.\n아래 starter에 있는 average()를 활용하세요. (sorted의 key를 써도 좋아요)",
             "starter": "def average(nums):\n    if not nums:\n        return 0\n    return round(sum(nums) / len(nums), 1)\n\n\ndef ranking(scores):\n    # 여기에 코드를 작성하세요\n    pass\n",
             "tests": [{"call": "ranking({'민지': [90], '철수': [70], '영희': [85]})", "expected": ["민지", "영희", "철수"]},
                       {"call": "ranking({'b': [80], 'a': [80], 'c': [90]})", "expected": ["c", "a", "b"]},
                       {"call": "ranking({})", "expected": [], "hidden": True},
                       {"call": "ranking({'x': [50, 100], 'y': [80, 80]})", "expected": ["y", "x"], "hidden": True}],
             "hints": ["sorted(scores, key=...)는 키(이름)들을 정렬해요. key가 (-평균, 이름) 튜플을 돌려주면 '평균 내림차순, 이름 오름차순'이 돼요.",
                       "return sorted(scores, key=lambda name: (-average(scores[name]), ___))"],
             "solution": "def average(nums):\n    if not nums:\n        return 0\n    return round(sum(nums) / len(nums), 1)\n\n\ndef ranking(scores):\n    return sorted(scores, key=lambda n: (-average(scores[n]), n))\n"},
        ],
    },
    {
        "id": "proj_todo", "title": "실행 취소가 되는 할 일 앱", "emoji": "✅", "theme": "life", "level": 2,
        "clients": ["자취 1년 차 대학생", "야근이 잦은 신입 사원", "시험 기간 고등학생"],
        "goal": "'add 할일', 'done 할일', 'undo' 명령을 처리하는 할 일 관리 프로그램. 실수로 지워도 undo로 되돌릴 수 있어요.",
        "uses": ["리스트", "스택", "문자열 나누기"],
        "blueprint": {
            "data": [{"name": "tasks", "type": "리스트 [할일, ...]", "desc": "남은 할 일을 순서대로 담는다"},
                     {"name": "history", "type": "스택 (리스트)", "desc": "바뀌기 직전 상태를 쌓아두고 undo 때 꺼낸다"}],
            "functions": [{"name": "run_todo(commands)", "role": "명령 목록을 차례로 처리하고 최종 할 일 목록을 돌려준다",
                           "io": "['add 운동', 'undo'] → []"}],
            "flow": ["명령 한 줄 꺼내기", "명령어와 내용으로 나누기", "add/done이면 현재 상태를 스택에 저장 후 변경", "undo면 스택에서 직전 상태 꺼내기", "모든 명령 처리 후 목록 반환"],
        },
        "code": "def run_todo(commands):\n    tasks = []\n    history = []                    # 스택: 바뀌기 직전 상태를 쌓아둔다\n    for line in commands:\n        cmd, _, arg = line.partition(\" \")\n        if cmd == \"add\":\n            history.append(tasks[:])\n            tasks.append(arg)\n        elif cmd == \"done\" and arg in tasks:\n            history.append(tasks[:])\n            tasks.remove(arg)\n        elif cmd == \"undo\" and history:\n            tasks = history.pop()\n    return tasks\n\n\ncommands = [\"add 운동하기\", \"add 파이썬 공부\", \"done 운동하기\",\n            \"add 장보기\", \"undo\", \"undo\"]\nfor i, t in enumerate(run_todo(commands), 1):\n    print(f\"{i}. {t}\")\n",
        "core": [
            {"title": "명령어 / 내용 나누기", "code": "cmd, _, arg = line.partition(\" \")",
             "explain": "첫 번째 공백을 기준으로 앞(명령어)과 뒤(내용)로 나눠요. split(maxsplit=1)로도 비슷하게 할 수 있어요.",
             "links": [{"kind": "vocab", "id": "split"}]},
            {"title": "바꾸기 전에 스냅샷 저장", "code": "history.append(tasks[:])",
             "explain": "tasks[:]는 복사본이에요. 복사하지 않고 tasks를 그대로 넣으면 나중에 같이 바뀌어서 되돌릴 수 없어요.",
             "links": [{"kind": "vocab", "id": "slice"}, {"kind": "lesson", "id": "ds_list"}]},
            {"title": "undo = 스택 pop", "code": "tasks = history.pop()",
             "explain": "가장 최근 변경을 먼저 되돌리는 LIFO. 스택이 비었으면 되돌릴 게 없으니 무시해요.",
             "links": [{"kind": "lesson", "id": "ds_stack"}, {"kind": "vocab", "id": "pop"}]},
        ],
        "tasks": [
            {"id": "tp_todo_parse", "title": "명령 해석기 튼튼하게 만들기", "exp": 25,
             "desc": "사용자는 공백을 막 넣고 대문자도 섞어 써요. 문자열 line을 받아 `(명령어, 내용)` 튜플을 돌려주는 `parse_command(line)`을 만드세요.\n- 앞뒤 공백은 지우고, 명령어는 소문자로\n- 명령어 뒤 공백이 여러 칸이어도 내용만 깔끔하게 (내용 안쪽 공백은 유지)\n- 내용이 없으면 빈 문자열\n예: \"  ADD   공부 하기 \" → (\"add\", \"공부 하기\")",
             "starter": "def parse_command(line):\n    # 여기에 코드를 작성하세요\n    pass\n",
             "tests": [{"call": "parse_command('  ADD   공부 하기 ')", "expected": ("add", "공부 하기")},
                       {"call": "parse_command('undo')", "expected": ("undo", "")},
                       {"call": "parse_command('Done 운동')", "expected": ("done", "운동"), "hidden": True},
                       {"call": "parse_command('   ')", "expected": ("", ""), "hidden": True}],
             "hints": ["line.strip().split(maxsplit=1)은 최대 한 번만 나눠서 [명령어, 나머지]를 줘요. 나머지가 없을 때를 따로 처리하세요.",
                       "parts = line.strip().split(maxsplit=1)\nif not parts:\n    return (\"\", \"\")\ncmd = parts[0].lower()\narg = parts[1] if len(parts) > 1 else ___\nreturn (cmd, arg)"],
             "solution": "def parse_command(line):\n    parts = line.strip().split(maxsplit=1)\n    if not parts:\n        return ('', '')\n    return (parts[0].lower(), parts[1].strip() if len(parts) > 1 else '')\n"},
            {"id": "tp_todo_clear", "title": "'clear' 명령 추가하기", "exp": 35,
             "desc": "전체 코드의 run_todo를 바탕으로, 할 일을 모두 지우는 `clear` 명령을 지원하는 `run_todo_clear(commands)`를 만드세요.\n- clear도 undo로 되돌릴 수 있어야 해요\n- 할 일이 없을 때의 clear는 아무 일도 하지 않아요 (스택에도 쌓지 않음)",
             "starter": "def run_todo_clear(commands):\n    tasks = []\n    history = []\n    for line in commands:\n        cmd, _, arg = line.partition(\" \")\n        if cmd == \"add\":\n            history.append(tasks[:])\n            tasks.append(arg)\n        elif cmd == \"done\" and arg in tasks:\n            history.append(tasks[:])\n            tasks.remove(arg)\n        elif cmd == \"undo\" and history:\n            tasks = history.pop()\n        # 여기에 clear를 추가하세요\n    return tasks\n",
             "tests": [{"call": "run_todo_clear(['add a', 'add b', 'clear'])", "expected": []},
                       {"call": "run_todo_clear(['add a', 'clear', 'undo'])", "expected": ["a"]},
                       {"call": "run_todo_clear(['clear', 'undo'])", "expected": [], "hidden": True},
                       {"call": "run_todo_clear(['add a', 'add b', 'done a', 'clear', 'undo', 'undo'])", "expected": ["a", "b"], "hidden": True},
                       {"call": "run_todo_clear(['add a', 'clear', 'clear', 'undo'])", "expected": ["a"], "hidden": True}],
             "hints": ["add/done과 똑같이 '바꾸기 전에 history에 저장 → 변경' 순서예요. 단, tasks가 비어 있지 않을 때만요.",
                       "elif cmd == \"clear\" and tasks:\n    history.append(tasks[:])\n    tasks = ___"],
             "solution": "def run_todo_clear(commands):\n    tasks = []\n    history = []\n    for line in commands:\n        cmd, _, arg = line.partition(' ')\n        if cmd == 'add':\n            history.append(tasks[:])\n            tasks.append(arg)\n        elif cmd == 'done' and arg in tasks:\n            history.append(tasks[:])\n            tasks.remove(arg)\n        elif cmd == 'undo' and history:\n            tasks = history.pop()\n        elif cmd == 'clear' and tasks:\n            history.append(tasks[:])\n            tasks = []\n    return tasks\n"},
        ],
    },
    {
        "id": "proj_cafe", "title": "카페 주문 대기열 시뮬레이터", "emoji": "☕", "theme": "shop", "level": 2,
        "clients": ["역 앞 테이크아웃 카페 사장님", "학교 앞 분식집 사장님", "축제 부스 운영팀"],
        "goal": "손님 주문의 총액을 계산하고, 주문이 들어온 순서대로 만들 때 각 음료가 몇 분에 완성되는지 시뮬레이션하는 프로그램",
        "uses": ["딕셔너리", "큐 (deque)", "누적 합"],
        "blueprint": {
            "data": [{"name": "menu", "type": "딕셔너리 {메뉴: 가격}", "desc": "메뉴 이름으로 가격 찾기"},
                     {"name": "make_time", "type": "딕셔너리 {메뉴: 분}", "desc": "메뉴별 제조 시간"},
                     {"name": "q", "type": "큐 (deque)", "desc": "결제한 순서대로 제조 대기"}],
            "functions": [{"name": "order_total(items)", "role": "주문한 메뉴들의 총액", "io": "['아메리카노', '녹차'] → 6500"},
                          {"name": "finish_times(orders)", "role": "큐에서 하나씩 꺼내 만들며 완성 시각 기록", "io": "['아메리카노', '카페라떼'] → [('아메리카노', 2), ('카페라떼', 5)]"}],
            "flow": ["메뉴판·제조 시간 준비", "주문 총액 계산", "주문을 큐에 넣기", "큐에서 하나씩 꺼내 시계를 제조 시간만큼 진행", "완성 시각 출력"],
        },
        "code": "from collections import deque\n\nmenu = {\"아메리카노\": 3000, \"카페라떼\": 4000, \"녹차\": 3500}\nmake_time = {\"아메리카노\": 2, \"카페라떼\": 3, \"녹차\": 2}   # 분\n\n\ndef order_total(items):\n    total = 0\n    for name in items:\n        total += menu[name]\n    return total\n\n\ndef finish_times(orders):\n    q = deque(orders)            # 결제한 순서대로 줄 서기\n    clock = 0\n    done = []\n    while q:\n        name = q.popleft()\n        clock += make_time[name]\n        done.append((name, clock))\n    return done\n\n\ncart = [\"아메리카노\", \"카페라떼\", \"녹차\"]\nprint(\"총액:\", order_total(cart), \"원\")\nfor name, t in finish_times(cart):\n    print(f\"{name} → {t}분에 완성\")\n",
        "core": [
            {"title": "메뉴판은 딕셔너리", "code": "total += menu[name]",
             "explain": "메뉴 이름으로 가격을 바로 꺼내요. 없는 메뉴면 KeyError가 나니 실제 서비스에서는 in이나 get으로 확인해요.",
             "links": [{"kind": "lesson", "id": "ds_dict"}, {"kind": "vocab", "id": "get"}]},
            {"title": "먼저 온 주문 먼저", "code": "q = deque(orders)\nname = q.popleft()",
             "explain": "큐의 맨 앞에서 꺼내는 FIFO. 리스트의 pop(0)보다 deque의 popleft()가 빨라요.",
             "links": [{"kind": "lesson", "id": "ds_queue"}]},
            {"title": "시계 = 누적 합", "code": "clock += make_time[name]",
             "explain": "앞 주문이 끝나야 다음 주문을 시작하므로, 제조 시간을 차례로 더한 값이 완성 시각이에요.",
             "links": [{"kind": "lesson", "id": "algo_max"}, {"kind": "vocab", "id": "while"}]},
        ],
        "tasks": [
            {"id": "tp_cafe_coupon", "title": "쿠폰 할인 계산기", "exp": 25,
             "desc": "메뉴판 menu와 주문 목록 items를 받아 총액을 돌려주는 `total_with_coupon(menu, items)`를 만드세요.\n- 메뉴판에 없는 메뉴는 무시해요\n- 총액이 10000원 이상이면 1000원 할인해요",
             "starter": "def total_with_coupon(menu, items):\n    # 여기에 코드를 작성하세요\n    pass\n",
             "tests": [{"call": "total_with_coupon({'A': 3000, 'B': 4000}, ['A', 'B', 'B'])", "expected": 10000},
                       {"call": "total_with_coupon({'A': 3000}, ['A'])", "expected": 3000},
                       {"call": "total_with_coupon({'A': 3000}, ['A', 'Z'])", "expected": 3000, "hidden": True},
                       {"call": "total_with_coupon({'A': 5000}, ['A', 'A'])", "expected": 9000, "hidden": True},
                       {"call": "total_with_coupon({}, [])", "expected": 0, "hidden": True}],
             "hints": ["for name in items: 안에서 if name in menu: 일 때만 더하세요. 다 더한 뒤 10000 이상인지 확인해요.",
                       "total = 0\nfor name in items:\n    if name in menu:\n        total += menu[name]\nif total >= 10000:\n    total -= ___\nreturn total"],
             "solution": "def total_with_coupon(menu, items):\n    total = sum(menu[n] for n in items if n in menu)\n    if total >= 10000:\n        total -= 1000\n    return total\n"},
            {"id": "tp_cafe_wait", "title": "대기 시간 계산하기", "exp": 25,
             "desc": "주문별 제조 시간 목록 durations를 받아, 각 주문이 **만들기 시작할 때까지 기다린 시간** 목록을 돌려주는 `wait_times(durations)`를 만드세요.\n예: [2, 3, 2] → [0, 2, 5] (첫 주문은 바로 시작, 두 번째는 2분 대기, 세 번째는 2+3분 대기)",
             "starter": "def wait_times(durations):\n    # 여기에 코드를 작성하세요\n    pass\n",
             "tests": [{"call": "wait_times([2, 3, 2])", "expected": [0, 2, 5]},
                       {"call": "wait_times([5])", "expected": [0]},
                       {"call": "wait_times([])", "expected": [], "hidden": True},
                       {"call": "wait_times([1, 1, 1, 1])", "expected": [0, 1, 2, 3], "hidden": True}],
             "hints": ["clock = 0에서 시작해서, 주문마다 '지금 clock을 기록 → clock에 제조 시간 더하기' 순서로 진행해요.",
                       "clock = 0\nresult = []\nfor d in durations:\n    result.append(clock)\n    clock += ___\nreturn result"],
             "solution": "def wait_times(durations):\n    clock, result = 0, []\n    for d in durations:\n        result.append(clock)\n        clock += d\n    return result\n"},
            {"id": "tp_cafe_two", "title": "바리스타 두 명으로 늘리기", "exp": 40,
             "desc": "바리스타가 두 명이 되었어요. 주문은 들어온 순서대로, **먼저 손이 비는 바리스타**가 맡아요(동시에 비면 1번 바리스타). 각 주문의 완성 시각 목록을 돌려주는 `two_baristas(durations)`를 만드세요.\n예: [2, 3, 2] → [2, 3, 4] (세 번째 주문은 2분에 손이 빈 1번이 맡아 4분에 완성)",
             "starter": "def two_baristas(durations):\n    free = [0, 0]     # 각 바리스타의 손이 비는 시각\n    result = []\n    # 여기에 코드를 작성하세요\n    return result\n",
             "tests": [{"call": "two_baristas([2, 3, 2])", "expected": [2, 3, 4]},
                       {"call": "two_baristas([4, 1, 1, 1])", "expected": [4, 1, 2, 3]},
                       {"call": "two_baristas([])", "expected": [], "hidden": True},
                       {"call": "two_baristas([1, 1, 1, 1, 1])", "expected": [1, 1, 2, 2, 3], "hidden": True}],
             "hints": ["주문마다 free[0]과 free[1] 중 작은 쪽(같으면 0번)을 고르고, 그 바리스타의 free에 제조 시간을 더한 값이 완성 시각이에요.",
                       "for d in durations:\n    i = 0 if free[0] <= free[1] else 1\n    free[i] += d\n    result.append(free[___])"],
             "solution": "def two_baristas(durations):\n    free = [0, 0]\n    result = []\n    for d in durations:\n        i = 0 if free[0] <= free[1] else 1\n        free[i] += d\n        result.append(free[i])\n    return result\n"},
        ],
    },
    {
        "id": "proj_maze", "title": "미로 최단 거리 내비게이션", "emoji": "🧭", "theme": "game", "level": 3,
        "clients": ["인디 게임 개발자", "로봇 청소기 스타트업", "방탈출 카페 운영자"],
        "goal": "벽(#)과 길(.)로 된 미로에서 S(출발)부터 E(출구)까지 가장 짧은 거리를 찾는 프로그램",
        "uses": ["2차원 리스트", "큐 (BFS)", "집합 (방문 기록)"],
        "blueprint": {
            "data": [{"name": "maze", "type": "문자열 리스트 (2차원 격자)", "desc": "grid[행][열]로 칸을 읽는다"},
                     {"name": "q", "type": "큐 (deque)", "desc": "(행, 열, 걸음 수)를 가까운 순서대로"},
                     {"name": "visited", "type": "집합 {(행, 열)}", "desc": "이미 간 칸 기록"}],
            "functions": [{"name": "find(grid, ch)", "role": "문자의 위치 찾기", "io": "maze, 'S' → (0, 0)"},
                          {"name": "shortest_path(grid)", "role": "BFS로 S→E 최단 걸음 수 (없으면 -1)", "io": "maze → 10"}],
            "flow": ["S·E 위치 찾기", "S를 큐에 넣고 방문 표시", "큐에서 칸을 꺼내 E인지 확인", "상하좌우의 갈 수 있는 칸을 걸음+1로 큐에 넣기", "큐가 비면 길 없음(-1)"],
        },
        "code": "from collections import deque\n\nmaze = [\n    \"S.#....\",\n    \".##.##.\",\n    \"...#..E\",\n    \".#...#.\",\n]\n\n\ndef find(grid, ch):\n    for r, row in enumerate(grid):\n        c = row.find(ch)\n        if c != -1:\n            return (r, c)\n    return None\n\n\ndef shortest_path(grid):\n    start, goal = find(grid, \"S\"), find(grid, \"E\")\n    q = deque([(start[0], start[1], 0)])\n    visited = {start}\n    while q:\n        r, c, dist = q.popleft()\n        if (r, c) == goal:\n            return dist\n        for dr, dc in [(-1, 0), (1, 0), (0, -1), (0, 1)]:\n            nr, nc = r + dr, c + dc\n            if (0 <= nr < len(grid) and 0 <= nc < len(grid[0])\n                    and grid[nr][nc] != \"#\" and (nr, nc) not in visited):\n                visited.add((nr, nc))\n                q.append((nr, nc, dist + 1))\n    return -1\n\n\nprint(\"최단 거리:\", shortest_path(maze), \"칸\")\n",
        "core": [
            {"title": "격자 = 문자열의 리스트", "code": "grid[nr][nc] != \"#\"",
             "explain": "grid[행]은 한 줄(문자열), grid[행][열]은 한 칸이에요. 범위를 벗어나지 않는지 먼저 확인해야 IndexError가 안 나요.",
             "links": [{"kind": "vocab", "id": "list_index"}, {"kind": "lesson", "id": "ds_list"}]},
            {"title": "가까운 칸부터 = 큐", "code": "r, c, dist = q.popleft()\n...\nq.append((nr, nc, dist + 1))",
             "explain": "먼저 발견한 칸을 먼저 꺼내므로 거리 0, 1, 2… 순서로 퍼져나가요. 그래서 E를 처음 꺼낸 순간이 최단 거리예요.",
             "links": [{"kind": "lesson", "id": "ds_queue"}]},
            {"title": "다시 가지 않기 = 집합", "code": "visited.add((nr, nc))",
             "explain": "큐에 넣을 때 방문 표시를 해야 같은 칸이 여러 번 들어가지 않아요. 좌표 튜플을 집합에 담아요.",
             "links": [{"kind": "lesson", "id": "ds_set"}]},
        ],
        "tasks": [
            {"id": "tp_maze_open", "title": "갈 수 있는 칸 세기", "exp": 20,
             "desc": "격자 grid(문자열 리스트)를 받아 벽('#')이 아닌 칸의 개수를 돌려주는 `count_open(grid)`를 만드세요.",
             "starter": "def count_open(grid):\n    # 여기에 코드를 작성하세요\n    pass\n",
             "tests": [{"call": "count_open(['S.#', '..E'])", "expected": 5},
                       {"call": "count_open(['#'])", "expected": 0},
                       {"call": "count_open(['S.E'])", "expected": 3, "hidden": True},
                       {"call": "count_open([])", "expected": 0, "hidden": True}],
             "hints": ["행마다 for row in grid:, 칸마다 for ch in row: 로 이중 반복하며 '#'이 아닌 칸을 세요.",
                       "cnt = 0\nfor row in grid:\n    for ch in row:\n        if ch != '#':\n            cnt += 1\nreturn ___"],
             "solution": "def count_open(grid):\n    return sum(1 for row in grid for ch in row if ch != '#')\n"},
            {"id": "tp_maze_reach", "title": "도달 가능한 칸 세기", "exp": 35,
             "desc": "S에서 출발해 상하좌우로 이동할 때 **도달할 수 있는 칸의 개수**(S 포함)를 돌려주는 `reachable_count(grid)`를 만드세요.\n전체 코드의 BFS를 활용하되, E에서 멈추지 말고 끝까지 퍼져나가세요.",
             "starter": "from collections import deque\n\n\ndef reachable_count(grid):\n    for r, row in enumerate(grid):\n        if 'S' in row:\n            start = (r, row.index('S'))\n    # 여기에 BFS를 작성하세요\n",
             "tests": [{"call": "reachable_count(['S.#', '#.E'])", "expected": 4},
                       {"call": "reachable_count(['S#E'])", "expected": 1},
                       {"call": "reachable_count(['S..', '###', '..E'])", "expected": 3, "hidden": True},
                       {"call": "reachable_count(['S'])", "expected": 1, "hidden": True}],
             "hints": ["큐와 visited 집합으로 BFS를 돌고, 반복이 끝난 뒤 len(visited)가 답이에요.",
                       "q = deque([start])\nvisited = {start}\nwhile q:\n    r, c = q.popleft()\n    for dr, dc in [(-1, 0), (1, 0), (0, -1), (0, 1)]:\n        nr, nc = r + dr, c + dc\n        if 0 <= nr < len(grid) and 0 <= nc < len(grid[0]) and grid[nr][nc] != '#' and (nr, nc) not in visited:\n            visited.add((nr, nc))\n            q.append((nr, nc))\nreturn len(___)"],
             "solution": "from collections import deque\n\n\ndef reachable_count(grid):\n    for r, row in enumerate(grid):\n        if 'S' in row:\n            start = (r, row.index('S'))\n    q = deque([start])\n    visited = {start}\n    while q:\n        r, c = q.popleft()\n        for dr, dc in [(-1, 0), (1, 0), (0, -1), (0, 1)]:\n            nr, nc = r + dr, c + dc\n            if 0 <= nr < len(grid) and 0 <= nc < len(grid[0]) and grid[nr][nc] != '#' and (nr, nc) not in visited:\n                visited.add((nr, nc))\n                q.append((nr, nc))\n    return len(visited)\n"},
            {"id": "tp_maze_far", "title": "가장 먼 칸까지의 거리", "exp": 40,
             "desc": "S에서 도달할 수 있는 칸 중 **가장 먼 칸까지의 최단 거리**를 돌려주는 `farthest(grid)`를 만드세요. (S만 있으면 0)\n예: ['S..', '#.#'] → 2",
             "starter": "from collections import deque\n\n\ndef farthest(grid):\n    for r, row in enumerate(grid):\n        if 'S' in row:\n            start = (r, row.index('S'))\n    # 여기에 코드를 작성하세요\n",
             "tests": [{"call": "farthest(['S..', '#.#'])", "expected": 2},
                       {"call": "farthest(['S'])", "expected": 0},
                       {"call": "farthest(['S.#', '..E'])", "expected": 3, "hidden": True},
                       {"call": "farthest(['S#.', '...'])", "expected": 4, "hidden": True}],
             "hints": ["큐에 (행, 열, 거리)를 넣는 BFS를 돌면서, 꺼낼 때마다 지금까지의 가장 큰 거리를 기억하세요. (최댓값 찾기 + BFS)",
                       "best = 0\nq = deque([(start[0], start[1], 0)])\nvisited = {start}\nwhile q:\n    r, c, d = q.popleft()\n    best = max(best, d)\n    ...  # 이웃을 d + 1로 넣기\nreturn ___"],
             "solution": "from collections import deque\n\n\ndef farthest(grid):\n    for r, row in enumerate(grid):\n        if 'S' in row:\n            start = (r, row.index('S'))\n    best = 0\n    q = deque([(start[0], start[1], 0)])\n    visited = {start}\n    while q:\n        r, c, d = q.popleft()\n        best = max(best, d)\n        for dr, dc in [(-1, 0), (1, 0), (0, -1), (0, 1)]:\n            nr, nc = r + dr, c + dc\n            if 0 <= nr < len(grid) and 0 <= nc < len(grid[0]) and grid[nr][nc] != '#' and (nr, nc) not in visited:\n                visited.add((nr, nc))\n                q.append((nr, nc, d + 1))\n    return best\n"},
        ],
    },
]

PROJECTS_BY_ID: Dict[str, Dict[str, Any]] = {p["id"]: p for p in PROJECTS}

_SITUATIONS = [
    "다음 주 월요일까지 첫 버전을 보고 싶대요.",
    "복잡한 기능보다 정확하게 동작하는 게 제일 중요하대요.",
    "나중에 기능을 더 붙일 수 있게 함수로 잘 나눠달래요.",
    "휴대폰에서도 결과를 확인하고 싶어 해요.",
]


def generate_project(theme: str, level: int, exclude: Optional[List[str]] = None,
                     rng: Optional[random.Random] = None) -> Dict[str, Any]:
    """테마·난이도에 맞는 프로젝트를 고르고 의뢰인·상황을 붙인다. 조건에 맞는 게 없으면 가까운 것으로."""
    rng = rng or random.Random()
    exclude = set(exclude or [])
    pool = [p for p in PROJECTS if (theme in ("", "any") or p["theme"] == theme) and (not level or p["level"] == level)]
    if not pool:
        pool = [p for p in PROJECTS if theme in ("", "any") or p["theme"] == theme] or \
               sorted(PROJECTS, key=lambda p: abs(p["level"] - (level or 1)))[:2]
    fresh = [p for p in pool if p["id"] not in exclude]
    project = rng.choice(fresh or pool)
    return {"project_id": project["id"], "client": rng.choice(project["clients"]), "situation": rng.choice(_SITUATIONS)}
