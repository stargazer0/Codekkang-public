"""
설계 시뮬레이터: 코드보다 '설계'를 먼저 연습한다.

시나리오 한 개 = 요구사항 읽기 → 자료구조·책임 결정(선택 문제) → 흐름도 블록을 실행 순서대로 배치
채점은 서버에서 한다 (정답·해설은 채점 후에만 내려보낸다).
흐름도 블록 kind: start / io(입력·출력) / process(처리) / decision(판단) / end
"""
import hashlib
import random
from typing import Dict, Any, List

SCENARIOS: List[Dict[str, Any]] = [
    {
        "id": "design_library", "title": "동네 도서관 대출 시스템", "emoji": "📚", "level": 1,
        "brief": "작은 동네 도서관에서 종이 대출 장부를 프로그램으로 바꾸고 싶어해요. 사서 선생님의 요청을 읽고 어떤 그릇(자료구조)에 무엇을 담을지, 대출 처리는 어떤 순서로 할지 설계해보세요.",
        "requirements": [
            "책 제목을 말하면 지금 빌릴 수 있는지 바로 알려줘야 해요.",
            "인기 책은 예약을 받고, 먼저 예약한 사람에게 먼저 빌려줘요.",
            "'최근 본 책' 화면은 가장 마지막에 본 책부터 보여줘요.",
        ],
        "decisions": [
            {"question": "요구사항 1: '책 제목 → 대출 상태'를 바로 찾으려면 어떤 자료구조가 알맞을까요?",
             "options": ["리스트", "딕셔너리", "스택", "큐"], "answer": 1, "concept": "dict",
             "explain": "제목(키)으로 상태(값)를 바로 찾아야 하므로 딕셔너리가 알맞아요. 책이 수만 권이어도 평균 O(1)로 찾아요."},
            {"question": "요구사항 2: 예약자 명단은 어떤 자료구조로 관리할까요?",
             "options": ["큐", "스택", "집합", "정렬된 리스트"], "answer": 0, "concept": "queue",
             "explain": "먼저 예약한 사람이 먼저 빌리는 FIFO 규칙이므로 큐가 딱 맞아요."},
            {"question": "요구사항 3: '최근 본 책' 목록에 어울리는 자료구조는?",
             "options": ["큐", "집합", "스택", "딕셔너리"], "answer": 2, "concept": "stack",
             "explain": "가장 마지막에 넣은 것을 가장 먼저 보여주는 LIFO 구조, 즉 스택이에요. (브라우저 '뒤로 가기'와 같은 원리)"},
            {"question": "borrow_book(title) 함수가 맡을 책임으로 가장 알맞은 것은?",
             "options": ["회원가입과 로그인까지 처리한다", "책 상태를 확인하고 대출 처리만 한다", "전체 책 목록을 화면에 그린다", "도서관 운영 시간을 계산한다"], "answer": 1, "concept": "srp",
             "explain": "좋은 설계는 '함수 하나 = 책임 하나'예요. 대출 함수는 대출에 필요한 확인과 처리만 맡고, 다른 일은 다른 함수에 맡겨요."},
        ],
        "flow": {
            "title": "책 한 권 대출 처리 흐름",
            "blocks": [
                {"id": "a", "kind": "start", "text": "시작"},
                {"id": "b", "kind": "io", "text": "빌릴 책 제목을 입력받는다"},
                {"id": "c", "kind": "decision", "text": "책 상태가 '대출 가능'인가? (아니오 → 예약 큐에 넣고 안내)"},
                {"id": "d", "kind": "process", "text": "상태를 '대출 중'으로 바꾸고 반납 예정일을 기록한다"},
                {"id": "e", "kind": "io", "text": "'대출 완료, 반납일: ○월 ○일'을 출력한다"},
                {"id": "f", "kind": "end", "text": "끝"},
            ],
            "order": ["a", "b", "c", "d", "e", "f"],
        },
        "takeaway": "무엇을 '찾는지'(제목으로 찾기 → 딕셔너리), 어떤 '순서'로 꺼내는지(먼저 온 순 → 큐, 최근 순 → 스택)를 보면 자료구조가 정해져요.",
    },
    {
        "id": "design_cafe", "title": "카페 주문 키오스크", "emoji": "☕", "level": 1,
        "brief": "동네 카페 사장님이 키오스크 프로그램을 의뢰했어요. 메뉴판, 장바구니, 주문 대기열을 어떻게 담을지와 주문 흐름을 설계해보세요.",
        "requirements": [
            "메뉴 이름을 누르면 가격이 바로 나와야 해요.",
            "장바구니에서 '방금 담은 것 취소' 버튼을 지원해요.",
            "결제가 끝난 주문은 들어온 순서대로 만들어요.",
            "오늘 쿠폰을 쓴 회원은 다시 쓰지 못하게 막아요.",
        ],
        "decisions": [
            {"question": "메뉴판(메뉴 이름 → 가격)을 담을 자료구조는?",
             "options": ["딕셔너리", "큐", "스택", "집합"], "answer": 0, "concept": "dict",
             "explain": "이름으로 가격을 바로 찾아야 하니 딕셔너리예요. menu[\"라떼\"] 처럼 꺼내요."},
            {"question": "'방금 담은 것 취소'를 쉽게 하려면 장바구니를 어떻게 다룰까요?",
             "options": ["맨 앞에서 꺼낸다", "맨 뒤에 넣고 맨 뒤에서 꺼낸다", "집합에 담는다", "매번 정렬한다"], "answer": 1, "concept": "stack",
             "explain": "가장 최근에 담은 것을 꺼내는 LIFO 동작이에요. 리스트의 append()/pop()이 바로 스택처럼 동작해요."},
            {"question": "제조 대기 중인 주문을 담을 자료구조는?",
             "options": ["스택", "집합", "큐", "딕셔너리"], "answer": 2, "concept": "queue",
             "explain": "먼저 결제한 주문을 먼저 만드는 FIFO이므로 큐예요."},
            {"question": "'오늘 쿠폰을 쓴 회원' 목록에 가장 알맞은 자료구조는?",
             "options": ["리스트", "집합", "스택", "큐"], "answer": 1, "concept": "set",
             "explain": "회원은 한 번만 기록되고, '이미 썼나?'를 빠르게 확인해야 해요. 집합의 in 검사는 평균 O(1)이에요."},
        ],
        "flow": {
            "title": "손님 한 명의 주문 흐름",
            "blocks": [
                {"id": "a", "kind": "start", "text": "시작"},
                {"id": "b", "kind": "io", "text": "메뉴를 고른다"},
                {"id": "c", "kind": "process", "text": "장바구니에 담는다"},
                {"id": "d", "kind": "decision", "text": "더 담을까? (예 → 메뉴 고르기로 돌아감)"},
                {"id": "e", "kind": "process", "text": "메뉴판에서 가격을 찾아 총액을 계산한다"},
                {"id": "f", "kind": "io", "text": "결제하고 주문 번호를 출력한다"},
                {"id": "g", "kind": "end", "text": "끝 (주문은 제조 큐로)"},
            ],
            "order": ["a", "b", "c", "d", "e", "f", "g"],
        },
        "takeaway": "한 화면 안에서도 기능마다 알맞은 그릇이 달라요. 메뉴판=딕셔너리, 장바구니 취소=스택, 대기열=큐, 중복 막기=집합.",
    },
    {
        "id": "design_wordquiz", "title": "출근길 단어 퀴즈 앱", "emoji": "🚇", "level": 2,
        "brief": "직장인을 위한 '하루 10단어' 퀴즈 앱을 만들어요. 틀린 단어를 다시 내주는 복습 기능이 핵심이에요. 데이터 설계와 퀴즈 진행 흐름을 정해보세요.",
        "requirements": [
            "단어를 보여주면 뜻을 맞히는 퀴즈예요.",
            "틀린 단어는 먼저 틀린 것부터 다시 출제해요.",
            "이미 맞힌 단어는 중복 없이 '외운 단어'로 기록해요.",
            "출제 순서는 매번 섞어서 내요.",
        ],
        "decisions": [
            {"question": "단어와 뜻을 함께 저장할 자료구조는?",
             "options": ["딕셔너리", "스택", "큐", "집합"], "answer": 0, "concept": "dict",
             "explain": "단어(키)로 뜻(값)을 바로 찾아 채점해야 하므로 딕셔너리예요."},
            {"question": "'먼저 틀린 단어부터 다시 출제'에 맞는 자료구조는?",
             "options": ["스택", "큐", "집합", "정렬"], "answer": 1, "concept": "queue",
             "explain": "먼저 들어온(먼저 틀린) 단어가 먼저 나가는 FIFO → 큐예요."},
            {"question": "'외운 단어' 기록에 알맞은 자료구조는?",
             "options": ["리스트", "큐", "집합", "스택"], "answer": 2, "concept": "set",
             "explain": "같은 단어를 여러 번 맞혀도 한 번만 기록되어야 하니 중복 없는 집합이 알맞아요."},
            {"question": "출제 순서를 섞으려면 단어들을 어떤 형태로 꺼내 섞을까요?",
             "options": ["딕셔너리 그대로 섞기", "집합으로 바꿔서 섞기", "리스트로 만들어서 섞기", "스택에 넣어서 섞기"], "answer": 2, "concept": "list",
             "explain": "섞기(shuffle)는 순서가 있는 리스트에서 해요. list(words.keys())로 만든 뒤 random.shuffle()을 써요."},
        ],
        "flow": {
            "title": "퀴즈 한 판 진행 흐름",
            "blocks": [
                {"id": "a", "kind": "start", "text": "시작"},
                {"id": "b", "kind": "process", "text": "단어 목록을 섞어서 출제 순서를 정한다"},
                {"id": "c", "kind": "io", "text": "단어 하나를 보여주고 뜻을 입력받는다"},
                {"id": "d", "kind": "decision", "text": "정답인가? (예 → 외운 단어 집합에 추가 / 아니오 → 오답 큐에 추가)"},
                {"id": "e", "kind": "decision", "text": "남은 단어가 있나? (예 → 다음 단어 출제로)"},
                {"id": "f", "kind": "io", "text": "점수와 오답 개수를 출력한다"},
                {"id": "g", "kind": "end", "text": "끝"},
            ],
            "order": ["a", "b", "c", "d", "e", "f", "g"],
        },
        "takeaway": "'반복'이 있는 흐름은 판단(마름모)에서 다시 위로 돌아가요. 판단 블록은 '무엇을 보고 갈 길을 나누는지'를 분명히 적어야 해요.",
    },
    {
        "id": "design_maze", "title": "미로 탈출 로봇", "emoji": "🤖", "level": 3,
        "brief": "로봇이 미로에서 출구까지 가장 짧은 길을 찾아야 해요. 가까운 칸부터 퍼져나가며 찾는 너비 우선 탐색(BFS)을 설계해보세요.",
        "requirements": [
            "미로는 격자 모양이고 벽(#)과 길(.)로 되어 있어요.",
            "출발점에서 가까운 칸부터 차례로 살펴봐요.",
            "한 번 간 칸은 다시 가지 않아요.",
            "출구에 도착하면 몇 칸 걸렸는지 알려줘요.",
        ],
        "decisions": [
            {"question": "미로 지도(격자)를 담기에 알맞은 형태는?",
             "options": ["2차원 리스트", "집합 하나", "큐 하나", "숫자 하나"], "answer": 0, "concept": "grid",
             "explain": "행과 열 번호로 칸을 바로 읽어야 하므로 grid[행][열]로 쓰는 2차원 리스트가 알맞아요."},
            {"question": "'가까운 칸부터 차례로' 살펴보려면 다음에 볼 칸들을 어디에 담을까요?",
             "options": ["스택", "큐", "집합", "정렬된 리스트"], "answer": 1, "concept": "bfs",
             "explain": "먼저 발견한 가까운 칸을 먼저 꺼내야 거리 순서가 지켜져요. 이것이 BFS이고 큐가 핵심이에요. 스택을 쓰면 한 방향으로 깊게 파고드는 DFS가 돼요."},
            {"question": "'이미 간 칸'을 기록하는 데 가장 알맞은 것은?",
             "options": ["리스트", "집합", "스택", "출력문"], "answer": 1, "concept": "set",
             "explain": "(행, 열) 좌표를 집합에 넣으면 '가봤나?' 검사가 평균 O(1)이에요. 리스트는 칸이 많아질수록 느려져요."},
            {"question": "출구까지의 거리를 알려면 큐에 무엇을 함께 넣으면 좋을까요?",
             "options": ["칸의 색깔", "(행, 열, 지금까지 걸음 수)", "미로 전체 복사본", "아무것도 필요 없다"], "answer": 1, "concept": "bfs",
             "explain": "칸을 꺼낼 때마다 걸음 수 + 1을 이웃에 넘겨주면, 출구를 처음 꺼냈을 때의 걸음 수가 최단 거리예요."},
        ],
        "flow": {
            "title": "BFS 최단 거리 탐색 흐름",
            "blocks": [
                {"id": "a", "kind": "start", "text": "시작"},
                {"id": "b", "kind": "process", "text": "출발 칸을 (행, 열, 0)으로 큐에 넣고 방문 표시"},
                {"id": "c", "kind": "decision", "text": "큐가 비었나? (예 → '길 없음' 출력 후 끝)"},
                {"id": "d", "kind": "process", "text": "큐 맨 앞에서 칸 하나를 꺼낸다"},
                {"id": "e", "kind": "decision", "text": "꺼낸 칸이 출구인가? (예 → 걸음 수 출력 후 끝)"},
                {"id": "f", "kind": "process", "text": "상하좌우 중 벽·방문하지 않은 칸을 걸음 수+1로 큐에 넣는다 (→ 큐 검사로)"},
                {"id": "g", "kind": "end", "text": "끝"},
            ],
            "order": ["a", "b", "c", "d", "e", "f", "g"],
        },
        "takeaway": "알고리즘의 성격은 자료구조가 정해요. 같은 탐색도 큐를 쓰면 BFS(최단 거리), 스택을 쓰면 DFS가 돼요.",
    },
]

SCENARIOS_BY_ID: Dict[str, Dict[str, Any]] = {s["id"]: s for s in SCENARIOS}
PASS_RATIO = 0.8

# 틀린 결정 옆에 다시 보여줄 핵심 개념 (설계 결정의 "concept" 키)
CONCEPTS: Dict[str, Dict[str, Any]] = {
    "dict": {"name": "딕셔너리 (키 → 값)",
             "text": "이름표(키)를 붙여 값을 넣고, 이름표로 바로 꺼내는 그릇이에요. '○○로 찾는다'는 요구가 보이면 딕셔너리를 먼저 떠올리세요. 몇 만 개여도 평균 O(1)로 찾아요.",
             "signal": "'~로 찾는다', '~을 누르면 ~가 나온다'",
             "open": {"kind": "lesson", "id": "ds_dict"}},
    "queue": {"name": "큐 (FIFO: 먼저 온 것 먼저)",
              "text": "뒤로 줄을 서고 앞에서 나가는 그릇이에요. 예약·주문 대기처럼 '들어온 순서대로 처리'해야 하면 큐예요. 파이썬은 collections.deque의 append / popleft를 써요.",
              "signal": "'먼저 ~한 순서대로', '대기열', '차례대로'",
              "open": {"kind": "lesson", "id": "ds_queue"}},
    "stack": {"name": "스택 (LIFO: 나중에 넣은 것 먼저)",
              "text": "한쪽 입구로만 넣고 빼는 그릇이에요. '최근 것부터', '방금 한 것 취소(undo)', '뒤로 가기'는 모두 스택이에요. 리스트의 append / pop이 그대로 스택이에요.",
              "signal": "'최근 ~부터', '취소', '되돌리기', '뒤로 가기'",
              "open": {"kind": "lesson", "id": "ds_stack"}},
    "set": {"name": "집합 (중복 없음 · 빠른 포함 검사)",
            "text": "같은 값을 두 번 넣어도 하나만 남는 그릇이에요. '이미 ~했나?'를 확인하는 in 검사가 평균 O(1)이라, 리스트로 처음부터 찾는 것보다 훨씬 빨라요.",
            "signal": "'중복 없이', '이미 ~했는지', '한 번만'",
            "open": {"kind": "lesson", "id": "ds_set"}},
    "list": {"name": "리스트 (순서가 있는 그릇)",
             "text": "넣은 순서가 그대로 유지되고 번호(인덱스)로 칸을 읽는 그릇이에요. 섞기·정렬처럼 '순서'를 바꾸는 작업은 순서가 있는 리스트에서 해요.",
             "signal": "'순서대로', '섞어서', '정렬해서', 'n번째'",
             "open": {"kind": "lesson", "id": "ds_list"}},
    "grid": {"name": "2차원 리스트 (격자)",
             "text": "리스트 안에 리스트(또는 문자열)를 담아 grid[행][열]로 칸을 읽어요. 지도·게임판·좌석표처럼 행과 열이 있는 데이터에 써요.",
             "signal": "'격자', '지도', '행과 열'",
             "open": {"kind": "lesson", "id": "ds_list"}},
    "bfs": {"name": "너비 우선 탐색 (BFS)",
            "text": "가까운 칸부터 한 겹씩 퍼져나가며 찾는 방법이에요. 다음에 볼 칸을 큐에 넣고 (위치, 걸음 수)를 함께 담으면, 목표를 처음 꺼낸 순간의 걸음 수가 최단 거리예요. 스택을 쓰면 한 길로 깊게 파는 DFS가 돼요.",
            "signal": "'가장 짧은', '가까운 것부터', '최단'",
            "open": {"kind": "lesson", "id": "ds_queue"}},
    "srp": {"name": "단일 책임 원칙 (함수 하나 = 일 하나)",
            "text": "함수는 이름이 말하는 한 가지 일만 해야 고치기 쉽고 재사용하기 좋아요. 대출 함수가 로그인까지 하면, 로그인 방식이 바뀔 때 대출 기능까지 망가질 수 있어요.",
            "signal": "함수 이름에 '그리고'가 들어가면 쪼갤 때",
            "open": None},
}
FLOW_CONCEPT = {
    "name": "흐름도 읽는 법",
    "text": "흐름도는 '시작 → 입력 → 판단/처리 → 출력 → 끝' 순서가 기본이에요. 판단(마름모)은 그 판단에 필요한 값이 준비된 뒤에 와야 하고, 괄호 안의 화살표는 '그 경우 어디로 돌아가는지'를 알려줘요.",
    "signal": "판단 블록 앞에 필요한 값이 있는지 확인",
    "open": None,
}


def public_scenario(s: Dict[str, Any]) -> Dict[str, Any]:
    """정답을 뺀 시나리오. 흐름도 블록은 시나리오마다 항상 같은 순서로 섞는다."""
    blocks = list(s["flow"]["blocks"])
    rng = random.Random(int(hashlib.md5(s["id"].encode()).hexdigest(), 16))
    while len(blocks) > 1 and [b["id"] for b in blocks] == s["flow"]["order"]:
        rng.shuffle(blocks)
    return {
        "id": s["id"], "title": s["title"], "emoji": s["emoji"], "level": s["level"],
        "brief": s["brief"], "requirements": s["requirements"],
        "decisions": [{"question": d["question"], "options": d["options"]} for d in s["decisions"]],
        "flow": {"title": s["flow"]["title"], "blocks": blocks},
    }


def grade_scenario(s: Dict[str, Any], choices: List[int], flow_order: List[str]) -> Dict[str, Any]:
    decisions = []
    for i, d in enumerate(s["decisions"]):
        picked = choices[i] if i < len(choices) else None
        ok = picked == d["answer"]
        decisions.append({"ok": ok, "picked": picked, "answer": d["answer"], "explain": d["explain"],
                          # 틀린 결정에만 핵심 개념을 다시 설명한다
                          "concept": None if ok else CONCEPTS.get(d.get("concept", ""))})
    flow_ok = list(flow_order) == s["flow"]["order"]
    # 위치별로 맞은 블록 표시 (어디서부터 틀렸는지 보여주기)
    position_ok = [i < len(flow_order) and flow_order[i] == bid for i, bid in enumerate(s["flow"]["order"])]
    total = len(s["decisions"]) + 2  # 흐름도는 2점
    score = sum(1 for d in decisions if d["ok"]) + (2 if flow_ok else 0)
    return {
        "decisions": decisions, "flow_ok": flow_ok, "flow_position_ok": position_ok,
        "correct_flow": s["flow"]["order"], "flow_concept": None if flow_ok else FLOW_CONCEPT,
        "score": score, "total": total,
        "passed": score / total >= PASS_RATIO, "takeaway": s["takeaway"],
    }
