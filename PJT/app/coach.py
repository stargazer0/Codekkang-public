"""
AI 코치 깡쌤: 레벨 테스트 · 수준 판정(하/중/상) · 맞춤 학습법 추천 · 스피치(말로 설명하기) 채점

기본은 '규칙 기반' 엔진(RuleBasedCoach). .env 에 AI_ENGINE=llm 과 AI_BASE_URL 을 넣으면
get_engine()이 LLM 코치(app/ai/coach.py, Qwen 등)를 돌려준다.
API(main.py)와 화면(learn.js)은 엔진이 무엇이든 같은 응답 모양을 쓴다.
(LLM 코치는 evaluate_speech 결과에 follow_up: '빠진 부분을 다시 묻는 질문'을 추가로 넣는다)

응답 모양 (엔진이 바뀌어도 유지할 것)
- evaluate_speech → {score, grade, breakdown{concept, structure, accuracy, delivery}, strengths[], improvements[],
                     covered[], missing[], model_answer, engine}
- recommend      → {level, level_key, level_source, overall, axes{concept, code, design, explain},
                     method{title, desc, steps[]}, actions[{title, desc, open}], weak[], engine}
"""
import re
from typing import Any, Dict, List, Optional, Protocol

from app.projects import PROJECTS, PROJECTS_BY_ID

# ---------------------------------------------------------------------------
# 난이도 3단계: 하 / 중 / 상  (콘텐츠의 level 1·2·3과 같은 뜻)
# ---------------------------------------------------------------------------
LEVELS = {1: "하", 2: "중", 3: "상"}
LEVEL_KEYS = {"low": 1, "mid": 2, "high": 3}
LEVEL_BY_NUM = {v: k for k, v in LEVEL_KEYS.items()}


def level_label(level: int) -> str:
    return LEVELS.get(int(level or 1), "하")


# ---------------------------------------------------------------------------
# 가입 레벨 테스트: 하 3문제(1점) · 중 3문제(2점) · 상 3문제(3점) = 18점
# ---------------------------------------------------------------------------
PLACEMENT: List[Dict[str, Any]] = [
    {"level": 1, "question": "다음 코드의 출력은?", "code": "print(len([3, 1, 4, 1]))",
     "options": ["3", "4", "5", "오류"], "answer": 1},
    {"level": 1, "question": "다음 코드의 출력은?", "code": "x = 7\nif x > 5:\n    print(\"크다\")\nelse:\n    print(\"작다\")",
     "options": ["크다", "작다", "크다 작다", "아무것도 안 나온다"], "answer": 0},
    {"level": 1, "question": "nums = [10, 20, 30] 에서 30을 꺼내는 코드는?", "code": "",
     "options": ["nums[3]", "nums[2]", "nums(2)", "nums.30"], "answer": 1},
    {"level": 2, "question": "다음 코드의 출력은?", "code": "total = 0\nfor i in range(1, 4):\n    total += i\nprint(total)",
     "options": ["3", "6", "10", "오류"], "answer": 1},
    {"level": 2, "question": "'이름으로 전화번호를 바로 찾기'에 가장 알맞은 자료구조는?", "code": "",
     "options": ["리스트", "딕셔너리", "큐", "문자열"], "answer": 1},
    {"level": 2, "question": "다음 코드의 출력은?", "code": "def f(a, b=2):\n    return a * b\n\nprint(f(3))",
     "options": ["3", "5", "6", "오류"], "answer": 2},
    {"level": 3, "question": "정렬된 데이터 1,000개에서 이진 탐색으로 찾을 때 최대 비교 횟수는 대략?", "code": "",
     "options": ["10번", "100번", "500번", "1,000번"], "answer": 0},
    {"level": 3, "question": "다음 코드의 출력은?", "code": "def fact(n):\n    if n <= 1:\n        return 1\n    return n * fact(n - 1)\n\nprint(fact(4))",
     "options": ["4", "10", "24", "무한 반복"], "answer": 2},
    {"level": 3, "question": "다음 코드의 출력은?", "code": "from collections import deque\nq = deque([1, 2])\nq.append(3)\nq.popleft()\nprint(list(q))",
     "options": ["[1, 2]", "[2, 3]", "[1, 3]", "[3]"], "answer": 1},
]
PLACEMENT_MAX = sum(q["level"] for q in PLACEMENT)
EXPERIENCE = ["코딩은 처음이에요", "조금 따라 해봤어요", "혼자 작은 프로그램을 만들 수 있어요"]


def public_placement() -> Dict[str, Any]:
    return {"questions": [{"idx": i, "level": level_label(q["level"]), "question": q["question"],
                           "code": q["code"], "options": q["options"]} for i, q in enumerate(PLACEMENT)],
            "experience": EXPERIENCE}


def grade_placement(answers: List[int], experience: int) -> Dict[str, Any]:
    score, per_level = 0, {1: [0, 0], 2: [0, 0], 3: [0, 0]}
    review = []
    for i, q in enumerate(PLACEMENT):
        picked = answers[i] if i < len(answers) else -1
        ok = picked == q["answer"]
        per_level[q["level"]][1] += 1
        if ok:
            score += q["level"]
            per_level[q["level"]][0] += 1
        review.append({"idx": i, "ok": ok, "answer": q["answer"], "picked": picked})
    ratio = score / PLACEMENT_MAX
    # '상'은 상 문제를 2개 이상 맞혀야, '중'은 중 문제를 2개 이상 맞혀야 받을 수 있다
    if ratio >= 0.72 and per_level[3][0] >= 2:
        level = 3
    elif ratio >= 0.38 and per_level[2][0] >= 2:
        level = 2
    else:
        level = 1
    # 처음이라고 답했는데 우연히 높게 나오면 한 단계 조심스럽게
    if experience == 0 and level == 3:
        level = 2
    return {"score": score, "max": PLACEMENT_MAX, "ratio": round(ratio, 2), "level": level,
            "level_label": level_label(level), "level_key": LEVEL_BY_NUM[level],
            "per_level": {level_label(k): {"correct": v[0], "total": v[1]} for k, v in per_level.items()},
            "review": review}


# ---------------------------------------------------------------------------
# 가상 프로젝트 코드 채점 가중치
#   과제 하나 점수: 통과 = 100 - 힌트 단계당 15 - (통과 전 실패 1회당 8, 최대 32)
#                   미통과 = 가장 많이 통과한 테스트 비율 × 50
#   가중치 = 과제 EXP × 프로젝트 난이도(하1·중2·상3)  → 어려운 프로젝트·큰 과제일수록 수준 판정에 크게 반영
# ---------------------------------------------------------------------------
def project_code_score(task_stats: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    """task_stats: {task_id: {passed, fails_before_pass, best_ratio, hints}} (제출한 적 있는 과제만)"""
    total_w, total = 0.0, 0.0
    projects = []
    for p in PROJECTS:
        p_w, p_sum, rows = 0.0, 0.0, []
        for t in p["tasks"]:
            st = task_stats.get(t["id"])
            if not st:
                continue
            if st["passed"]:
                s = 100 - 15 * st["hints"] - min(32, 8 * st["fails_before_pass"])
            else:
                s = 50 * st["best_ratio"]
            s = max(0.0, min(100.0, s))
            w = t.get("exp", 20) * p["level"]
            p_w += w
            p_sum += s * w
            rows.append({"task_id": t["id"], "title": t["title"], "score": round(s), "weight": w,
                         "passed": st["passed"], "hints": st["hints"], "fails": st["fails_before_pass"]})
        if rows:
            projects.append({"id": p["id"], "title": p["title"], "emoji": p["emoji"], "level": level_label(p["level"]),
                             "score": round(p_sum / p_w), "tasks": rows})
            total_w += p_w
            total += p_sum
    return {"score": round(total / total_w) if total_w else None, "projects": projects}


# ---------------------------------------------------------------------------
# 스피치 주제: 개념 주제 + 가상 프로젝트 설명 주제
#   groups: 꼭 나와야 할 핵심 내용 (각 그룹 안의 말 중 하나만 나와도 인정)
#   wrong : 자주 하는 오개념 (정규식 → 바로잡는 말)
# ---------------------------------------------------------------------------
CONCEPT_TOPICS: List[Dict[str, Any]] = [
    {"id": "sp_stack", "title": "스택", "level": 1, "prompt": "스택이 무엇이고 언제 쓰는지 친구에게 설명하듯 말해보세요.",
     "groups": [{"name": "나중에 넣은 것이 먼저 나온다 (LIFO)", "words": ["나중에 넣은", "마지막에 넣은", "최근에 넣은", "lifo", "후입선출", "나중에 들어간"]},
                {"name": "넣기 / 꺼내기 동작", "words": ["append", "push", "pop", "넣고", "꺼내", "쌓"]},
                {"name": "입구가 한 곳 (맨 위)", "words": ["맨 위", "한쪽", "위에서", "꼭대기", "top"]},
                {"name": "실생활·프로그램 예시", "words": ["뒤로 가기", "되돌리기", "실행 취소", "undo", "접시", "ctrl+z", "컨트롤 z", "호출 스택"]}],
     "wrong": [(r"먼저\s*넣은\s*(것|게|걸)?\s*(이|가)?\s*먼저\s*(나|꺼)", "먼저 넣은 것이 먼저 나오는 건 큐예요. 스택은 나중에 넣은 것이 먼저 나와요.")],
     "model": "스택은 나중에 넣은 것이 먼저 나오는 LIFO 구조예요. 입구가 맨 위 한 곳뿐이라 append로 쌓고 pop으로 맨 위를 꺼내요. 브라우저 뒤로 가기나 실행 취소처럼 '가장 최근 것부터' 되돌릴 때 써요."},
    {"id": "sp_queue", "title": "큐", "level": 1, "prompt": "큐가 무엇이고 스택과 무엇이 다른지 말해보세요.",
     "groups": [{"name": "먼저 들어온 것이 먼저 나간다 (FIFO)", "words": ["먼저 들어온", "먼저 온", "먼저 넣은", "fifo", "선입선출", "들어온 순서"]},
                {"name": "뒤로 들어와 앞으로 나감", "words": ["뒤로 들어", "앞에서 꺼", "앞으로 나", "맨 앞", "맨 뒤"]},
                {"name": "파이썬 도구 deque", "words": ["deque", "디큐", "덱", "popleft", "팝레프트"]},
                {"name": "실생활·프로그램 예시", "words": ["줄 서", "대기열", "주문", "예약", "번호표", "프린터", "bfs"]}],
     "wrong": [(r"나중에\s*(넣은|들어온)\s*(것|게)?\s*(이|가)?\s*먼저", "나중에 넣은 것이 먼저 나오는 건 스택이에요. 큐는 먼저 들어온 것이 먼저 나가요."),
               (r"pop\s*\(\s*0\s*\)\s*(이|가)?\s*(빠르|좋)", "리스트의 pop(0)은 모든 칸을 당겨서 느려요(O(n)). 큐는 deque의 popleft()를 쓰세요.")],
     "model": "큐는 먼저 들어온 것이 먼저 나가는 FIFO 구조예요. 뒤로 줄을 서고 앞에서 나가요. 파이썬에서는 collections.deque의 append와 popleft를 써요. 주문 대기열이나 예약처럼 들어온 순서대로 처리할 때 쓰고, 스택과는 꺼내는 쪽이 반대예요."},
    {"id": "sp_dict", "title": "딕셔너리", "level": 1, "prompt": "딕셔너리가 무엇이고 리스트보다 좋은 점이 무엇인지 말해보세요.",
     "groups": [{"name": "키와 값의 쌍", "words": ["키", "key", "값", "value", "이름표", "쌍"]},
                {"name": "키로 바로 찾는다", "words": ["바로 찾", "빠르게 찾", "키로 찾", "o(1)", "오일", "해시"]},
                {"name": "중괄호·꺼내는 방법", "words": ["중괄호", "{", "get", "대괄호", "d["]},
                {"name": "실생활·프로그램 예시", "words": ["사전", "전화번호", "메뉴판", "가격", "이름으로", "아이디"]}],
     "wrong": [(r"(키|key).{0,6}중복.{0,6}(가능|돼|된다|있다)", "딕셔너리의 키는 중복될 수 없어요. 같은 키에 다시 넣으면 값이 바뀌어요."),
               (r"순서.{0,4}(없|안\s*지켜)", "파이썬 3.7부터 딕셔너리는 넣은 순서를 기억해요. 다만 '순서로 찾는' 용도가 아니라 '키로 찾는' 용도예요.")],
     "model": "딕셔너리는 키와 값을 쌍으로 저장하는 자료구조예요. 사전에서 단어로 뜻을 찾듯 키로 값을 바로(평균 O(1)) 찾아요. 리스트는 처음부터 하나씩 봐야 하지만 딕셔너리는 해시로 위치를 계산해서 빨라요. 메뉴판처럼 '이름으로 가격 찾기'에 써요."},
    {"id": "sp_return", "title": "print와 return의 차이", "level": 1, "prompt": "함수에서 print와 return이 어떻게 다른지 말해보세요.",
     "groups": [{"name": "print는 화면에 보여주기만", "words": ["화면에", "출력", "보여주", "보여만"]},
                {"name": "return은 값을 돌려준다", "words": ["돌려주", "반환", "돌려받", "결과값", "넘겨"]},
                {"name": "return 값은 다시 쓸 수 있다", "words": ["변수에 저장", "담을 수", "다시 쓸", "계산에 쓸", "이어서", "재사용"]},
                {"name": "return을 만나면 함수가 끝난다", "words": ["함수가 끝", "종료", "빠져나", "멈춘"]}],
     "wrong": [(r"print.{0,10}(돌려주|반환)", "print는 값을 돌려주지 않아요. 화면에 보여주기만 하고 함수 결과는 None이에요.")],
     "model": "print는 값을 화면에 보여주기만 하고, return은 함수를 부른 곳으로 값을 돌려줘요. return으로 받은 값은 변수에 저장해 다른 계산에 다시 쓸 수 있어요. 또 return을 만나면 그 자리에서 함수가 끝나요."},
    {"id": "sp_binary", "title": "이진 탐색", "level": 2, "prompt": "이진 탐색이 어떻게 동작하고 왜 빠른지 말해보세요.",
     "groups": [{"name": "정렬된 데이터가 필요", "words": ["정렬", "순서대로 놓", "sorted"]},
                {"name": "가운데와 비교", "words": ["가운데", "중간", "mid", "절반"]},
                {"name": "범위를 반으로 줄인다", "words": ["반으로", "절반", "반씩", "범위를 줄", "버린"]},
                {"name": "시간 복잡도 O(log n)", "words": ["log", "로그", "logn"]}],
     "wrong": [(r"정렬.{0,6}(안\s*해도|필요\s*없)", "이진 탐색은 정렬된 데이터에서만 동작해요. 정렬이 안 되어 있으면 엉뚱한 쪽을 버려요.")],
     "model": "이진 탐색은 정렬된 데이터에서 가운데 값과 찾는 값을 비교해, 찾는 값이 없는 절반을 버리는 방법이에요. 한 번 비교할 때마다 범위가 반으로 줄어서 1,000개도 약 10번이면 찾아요. 그래서 시간 복잡도는 O(log n)이에요."},
    {"id": "sp_recursion", "title": "재귀", "level": 3, "prompt": "재귀 함수가 무엇이고 꼭 필요한 것이 무엇인지 말해보세요.",
     "groups": [{"name": "함수가 자기 자신을 부른다", "words": ["자기 자신", "자기를", "스스로 호출", "자신을 호출", "다시 부른"]},
                {"name": "멈추는 조건 (base case)", "words": ["멈추는 조건", "종료 조건", "기저", "base", "베이스", "탈출"]},
                {"name": "문제를 더 작게 만든다", "words": ["작은 문제", "더 작게", "n-1", "n - 1", "줄여", "쪼개"]},
                {"name": "호출 스택에 쌓인다", "words": ["스택", "쌓", "되돌아오", "거꾸로"]}],
     "wrong": [(r"(멈추는|종료)\s*조건.{0,6}(없어도|필요\s*없)", "멈추는 조건이 없으면 끝없이 호출되다가 RecursionError가 나요.")],
     "model": "재귀는 함수가 자기 자신을 다시 부르는 방법이에요. 매번 문제를 더 작게 만들어 부르고, 더 이상 쪼갤 수 없을 때 멈추는 조건(base case)에서 값을 돌려줘요. 호출은 스택에 쌓였다가 거꾸로 돌아오면서 답이 완성돼요."},
    {"id": "sp_bfs", "title": "너비 우선 탐색 (BFS)", "level": 3, "prompt": "BFS로 미로의 최단 거리를 찾는 방법을 말해보세요.",
     "groups": [{"name": "가까운 곳부터 퍼져나간다", "words": ["가까운", "한 칸씩", "퍼져", "너비", "넓게"]},
                {"name": "큐를 쓴다", "words": ["큐", "queue", "deque", "popleft"]},
                {"name": "방문 기록", "words": ["방문", "visited", "다시 가지", "이미 간", "집합"]},
                {"name": "걸음 수 = 최단 거리", "words": ["걸음", "거리", "dist", "최단", "처음 도착"]}],
     "wrong": [(r"bfs.{0,10}스택|스택.{0,10}bfs", "스택을 쓰면 한 길로 깊게 들어가는 DFS가 돼요. BFS는 큐를 써요.")],
     "model": "BFS는 출발점에서 가까운 칸부터 한 겹씩 퍼져나가며 찾는 방법이에요. 다음에 볼 칸을 큐에 넣고, 이미 간 칸은 visited 집합에 기록해 다시 가지 않아요. 큐에 (위치, 걸음 수)를 같이 넣으면 출구를 처음 꺼냈을 때의 걸음 수가 최단 거리예요."},
]

STRUCTURE_CUES = {
    "정의": ["이란", "란 ", "이에요", "예요", "입니다", "이다", "말해요", "뜻", "의미", "구조", "방법이"],
    "예시": ["예를 들", "예시", "예로", "처럼", "같은 경우", "예컨대", "가령"],
    "쓰임": ["때 써", "때 사용", "때 쓰", "경우에", "필요할 때", "쓰면 좋", "쓰는 이유", "왜냐하면", "때문에"],
}
FILLERS = ["음", "어", "그니까", "그러니까", "약간", "뭐지", "막", "이제", "뭐랄까", "그냥"]


def _project_topic(p: Dict[str, Any]) -> Dict[str, Any]:
    bp = p["blueprint"]
    groups = [{"name": f"{d['name']} : {d['type']}", "words": [d["name"]] + re.findall(r"[가-힣A-Za-z]{2,}", d["type"])[:2]}
              for d in bp["data"]]
    groups += [{"name": f"{f['name']} 의 역할", "words": [f["name"].split("(")[0], f["name"].split("(")[0].replace("_", " ")]}
               for f in bp["functions"]]
    groups.append({"name": "프로그램의 목적", "words": re.findall(r"[가-힣]{2,}", p["goal"])[:4]})
    return {"id": f"sp_{p['id']}", "title": f"{p['emoji']} {p['title']} 설명하기", "level": p["level"], "project": p["id"],
            "prompt": "의뢰인에게 내 프로그램을 소개하듯, 어떤 데이터를 어떤 그릇에 담았고 함수마다 무슨 일을 하는지 말해보세요.",
            "groups": groups, "wrong": [],
            "model": f"{p['goal']}이에요. " + " ".join(f"{d['name']}는 {d['type']}로, {d['desc']}." for d in bp["data"]) + " " +
                     " ".join(f"{f['name']}는 {f['role']}." for f in bp["functions"])}


SPEECH_TOPICS: List[Dict[str, Any]] = CONCEPT_TOPICS + [_project_topic(p) for p in PROJECTS]
SPEECH_BY_ID: Dict[str, Dict[str, Any]] = {t["id"]: t for t in SPEECH_TOPICS}


def public_topics() -> List[Dict[str, Any]]:
    return [{"id": t["id"], "title": t["title"], "level": level_label(t["level"]), "level_num": t["level"],
             "prompt": t["prompt"], "kind": "project" if t.get("project") else "concept",
             "checklist": [g["name"] for g in t["groups"]]} for t in SPEECH_TOPICS]


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").lower()).strip()


def _has(text: str, word: str) -> bool:
    w = word.lower()
    return w in text or w.replace(" ", "") in text.replace(" ", "")


# ---------------------------------------------------------------------------
# 엔진
# ---------------------------------------------------------------------------
class CoachEngine(Protocol):
    name: str

    def evaluate_speech(self, topic: Dict[str, Any], transcript: str, duration_sec: float) -> Dict[str, Any]: ...

    def recommend(self, stats: Dict[str, Any]) -> Dict[str, Any]: ...


class RuleBasedCoach:
    name = "rule"

    # ---------------- 스피치 채점 (100점) ----------------
    def evaluate_speech(self, topic: Dict[str, Any], transcript: str, duration_sec: float) -> Dict[str, Any]:
        text = _norm(transcript)
        words = [w for w in re.split(r"\s+", text) if w]
        n_words = len(words)

        covered = [g["name"] for g in topic["groups"] if any(_has(text, w) for w in g["words"])]
        missing = [g["name"] for g in topic["groups"] if g["name"] not in covered]
        concept = round(50 * len(covered) / max(1, len(topic["groups"])))

        cues = {k: any(c in text for c in v) for k, v in STRUCTURE_CUES.items()}
        structure = round(20 * sum(cues.values()) / len(cues))

        wrong_hits = [fix for pattern, fix in topic.get("wrong", []) if re.search(pattern, text)]
        accuracy = max(0, 15 - 8 * len(wrong_hits))

        fillers = sum(1 for w in words if w in FILLERS)
        filler_ratio = fillers / n_words if n_words else 0
        delivery = 15
        length_note = ""
        if n_words < 15:
            delivery -= 8
            length_note = "설명이 너무 짧아요. 정의 → 동작 방식 → 예시 순서로 세 문장 이상 말해보세요."
        elif n_words > 260:
            delivery -= 4
            length_note = "설명이 길어요. 핵심만 30초~1분 안에 말하는 연습을 해보세요."
        if filler_ratio > 0.08:
            delivery -= 5
        wpm = None
        if duration_sec and duration_sec > 3 and n_words:
            wpm = round(n_words / (duration_sec / 60))
            if wpm > 190 or wpm < 45:
                delivery -= 3
        delivery = max(0, delivery)

        if not n_words:
            concept = structure = accuracy = delivery = 0
        score = concept + structure + accuracy + delivery

        strengths, improvements = [], []
        if covered:
            strengths.append(f"핵심 내용 {len(covered)}개를 짚었어요: " + ", ".join(covered[:3]) + ("…" if len(covered) > 3 else ""))
        if cues["예시"]:
            strengths.append("예시를 들어 설명해서 듣는 사람이 이해하기 쉬웠어요.")
        if not wrong_hits and n_words >= 15:
            strengths.append("틀린 설명 없이 정확하게 말했어요.")
        for m in missing[:3]:
            improvements.append(f"'{m}' 이야기가 빠졌어요.")
        improvements += wrong_hits
        if not cues["정의"]:
            improvements.append("첫 문장에서 '○○는 ~이에요'처럼 한 문장으로 정의부터 말해보세요.")
        if not cues["예시"]:
            improvements.append("'예를 들어 ~처럼' 실생활이나 프로그램 예시를 하나 넣어보세요.")
        if not cues["쓰임"]:
            improvements.append("'~할 때 써요'처럼 언제 쓰는지까지 말하면 설계 감각이 보여요.")
        if length_note:
            improvements.append(length_note)
        if filler_ratio > 0.08:
            improvements.append(f"'음', '어' 같은 군말이 {fillers}번 나왔어요. 잠깐 멈추는 게 더 또렷하게 들려요.")
        if wpm and wpm > 190:
            improvements.append("말이 조금 빨라요. 핵심 단어 앞에서 한 박자 쉬어보세요.")

        grade = "S" if score >= 90 else "A" if score >= 75 else "B" if score >= 55 else "C"
        return {"score": score, "grade": grade,
                "breakdown": {"concept": {"score": concept, "max": 50, "label": "핵심 개념"},
                              "structure": {"score": structure, "max": 20, "label": "설명 구조"},
                              "accuracy": {"score": accuracy, "max": 15, "label": "정확성"},
                              "delivery": {"score": delivery, "max": 15, "label": "전달력"}},
                "strengths": strengths or ["끝까지 설명해본 것 자체가 좋은 연습이에요!"],
                "improvements": improvements[:6], "covered": covered, "missing": missing,
                "words": n_words, "wpm": wpm, "model_answer": topic["model"], "engine": self.name}

    # ---------------- 수준 판정 · 맞춤 학습법 ----------------
    def recommend(self, stats: Dict[str, Any]) -> Dict[str, Any]:
        """stats: main.py가 모은 학습 기록 (placement, quiz_acc, lessons, design, code, vocab, speech, weak, has_activity)"""
        axes = {
            "concept": stats.get("concept_score"),
            "code": stats.get("code_score"),
            "design": stats.get("design_score"),
            "explain": stats.get("speech_score"),
        }
        known = {k: v for k, v in axes.items() if v is not None}
        placement = stats.get("placement")  # {level, ratio} 또는 None
        activity = round(sum(known.values()) / len(known)) if known else None

        # 레벨 테스트 40% + 실제 학습 기록 60% (기록이 충분할 때만)
        if placement and activity is not None and stats.get("graded_count", 0) >= 3:
            overall = round(placement["ratio"] * 100 * 0.4 + activity * 0.6)
            source = "레벨 테스트 + 학습 기록"
        elif placement:
            overall = round(placement["ratio"] * 100)
            source = "레벨 테스트"
        elif activity is not None:
            overall = activity
            source = "학습 기록"
        else:
            overall, source = None, "아직 기록 없음"
        level = 1 if overall is None or overall < 45 else 2 if overall < 75 else 3
        if placement and source == "레벨 테스트":
            level = placement["level"]

        method = METHODS[level]
        actions = list(self._actions(level, axes, stats))
        weakest = min(known, key=known.get) if known else None
        return {"level": level_label(level), "level_num": level, "level_key": LEVEL_BY_NUM[level],
                "level_source": source, "overall": overall,
                "axes": {k: {"score": v, "label": AXIS_LABELS[k]} for k, v in axes.items()},
                "weakest": weakest and AXIS_LABELS[weakest],
                "method": method, "actions": actions[:4], "weak": stats.get("weak", [])[:4],
                "needs_placement": placement is None, "engine": self.name}

    def _actions(self, level: int, axes: Dict[str, Optional[int]], stats: Dict[str, Any]):
        weak = stats.get("weak", [])
        if weak:
            yield {"title": f"오답 복습: {weak[0]}", "desc": "지난번에 막힌 개념부터 다시 풀면 같은 실수를 막을 수 있어요.",
                   "open": {"tab": "tab-nav-notes"}}
        order = sorted((k for k, v in axes.items() if v is not None), key=lambda k: axes[k])
        missing_axes = [k for k, v in axes.items() if v is None]
        for k in order[:1] + missing_axes[:1]:
            yield AXIS_ACTIONS[k](level, stats)
        next_project = stats.get("next_project")
        if next_project:
            p = PROJECTS_BY_ID[next_project]
            yield {"title": f"내 수준({level_label(p['level'])}) 프로젝트: {p['emoji']} {p['title']}",
                   "desc": "과제를 통과할수록 코드 점수가 오르고, 어려운 프로젝트일수록 점수 반영이 커요.",
                   "open": {"kind": "project", "id": p["id"]}}
        yield {"title": "하루 3제", "desc": "단어 1 · 알고리즘 1 · 설계 1. 매일 5분이 가장 확실한 실력이에요.",
               "open": {"tab": "tab-nav-daily"}}


AXIS_LABELS = {"concept": "개념 이해", "code": "코드 구현", "design": "설계", "explain": "설명력"}

AXIS_ACTIONS = {
    "concept": lambda level, s: {"title": "개념 단어장 카드 10장", "desc": "개념 점수가 가장 낮아요. 오늘 복습할 단어부터 넘겨보세요.",
                                 "open": {"tab": "tab-nav-vocab"}},
    "code": lambda level, s: {"title": "레슨 과제 하나 직접 풀기" if level == 1 else "힌트 없이 과제 통과하기",
                              "desc": "코드 점수는 힌트·실패 횟수까지 반영돼요. 한 번에 통과하는 연습을 해봐요.",
                              "open": {"tab": "tab-nav-algo"}},
    "design": lambda level, s: {"title": "설계 시뮬레이터 한 판", "desc": "설계 점수를 올리려면 '무엇으로 찾고, 어떤 순서로 꺼내는지'를 연습해요.",
                                "open": {"tab": "tab-nav-design"}},
    "explain": lambda level, s: {"title": "깡쌤에게 말로 설명하기", "desc": "배운 개념을 말로 설명해보면 진짜 아는지 바로 드러나요.",
                                 "open": {"tab": "tab-nav-coach", "coach_tab": "speech"}},
}

METHODS = {
    1: {"title": "개념 → 따라 하기 (Bottom-up)",
        "desc": "지금은 기초 개념을 탄탄히 다질 때예요. 작은 개념을 하나씩 익히고, 눈으로 따라간 뒤 직접 써보는 순서가 가장 빨라요.",
        "steps": ["개념 단어장 카드로 명령어 뜻부터 외우기", "알고리즘·자료구조 '하' 레슨을 ① 개념 → ③ 따라가기까지 천천히",
                  "힌트권을 아끼지 말고 과제 끝까지 통과해보기", "'하' 난이도 가상 프로젝트로 전체 그림 맛보기"]},
    2: {"title": "설계 ↔ 구현 균형 (Middle-out)",
        "desc": "기초는 갖췄어요. 이제 '왜 이 자료구조인가'를 고르는 설계 감각과, 힌트 없이 구현하는 힘을 같이 키울 때예요.",
        "steps": ["설계 시뮬레이터로 자료구조 고르기 연습", "'중' 레슨 과제를 힌트 없이 도전",
                  "'중' 가상 프로젝트 과제로 기존 코드 고치고 늘리기", "깡쌤에게 개념을 말로 설명하며 빈틈 찾기"]},
    3: {"title": "프로젝트 중심 (Top-down)",
        "desc": "큰 그림부터 보는 게 더 효율적인 수준이에요. 완성된 프로그램을 먼저 돌려보고, 막히는 부분만 거꾸로 파고드세요.",
        "steps": ["'상' 가상 프로젝트부터 열어 전체 코드 실행", "핵심 코드 카드에서 모르는 개념만 골라 학습",
                  "과제를 모두 통과해 완성본 최종 실행하기", "내 프로젝트를 깡쌤에게 의뢰인 발표처럼 설명하기"]},
}


def get_engine() -> CoachEngine:
    """.env 의 AI_ENGINE=llm 이고 AI_BASE_URL 이 있으면 LLM 코치(app/ai/coach.py), 아니면 규칙 기반 코치.
    LLM 코치는 호출이 실패하면 스스로 규칙 기반 결과로 대체하므로, 부르는 쪽은 신경 쓸 필요 없다."""
    from app import config
    if config.AI.llm_enabled:
        from app.ai.coach import LLMCoach
        return LLMCoach()
    return RuleBasedCoach()


# ---------------------------------------------------------------------------
# 함수 하나를 '내 말로 설명하기' 채점 (가상 프로젝트 ④ 핵심 코드 작업 화면)
#   지금은 규칙 기반. AI 연결 후에는 이 함수 안에서 LLM 채점으로 바꾸면 된다 (응답 모양 유지).
#   응답: {score, passed, covered[], missing[], tips[], model_answer, engine}
# ---------------------------------------------------------------------------
EXPLAIN_PASS = 60
_JOSA = re.compile(r"(으로|에서|에게|까지|부터|처럼|하고|이며|이고|으로써|을|를|이|가|은|는|의|로|에|와|과|도|만)$")
_RETURN_CUES = ["돌려", "반환", "리턴", "return", "결과", "알려", "내놓", "출력", "구한", "구해", "찾아", "계산"]
_INPUT_CUES = ["받아", "받으면", "받고", "받은", "입력", "주면", "넣으면", "넘겨", "주어진", "매개"]
_ROLE_STOP = {"함수", "한다", "하기", "있는", "없으면", "그리고", "하나씩", "만들며", "바꾼다"}


def function_source(code: str, func_name: str) -> str:
    """전체 코드에서 def func_name(...) 부분만 잘라낸다."""
    lines = code.split("\n")
    start = next((i for i, l in enumerate(lines) if re.match(rf"\s*def\s+{re.escape(func_name)}\s*\(", l)), None)
    if start is None:
        return ""
    end = start + 1
    while end < len(lines) and (not lines[end].strip() or lines[end][:1] in (" ", "\t")):
        end += 1
    return "\n".join(lines[start:end]).rstrip()


def _root(word: str) -> str:
    w = _JOSA.sub("", word)
    return w if len(w) >= 2 else word


def evaluate_function_explain(project: Dict[str, Any], func: Dict[str, Any], text: str) -> Dict[str, Any]:
    t = _norm(text)
    fname = func["name"].split("(")[0]
    params = [p.strip() for p in func["name"][len(fname) + 1:].rstrip(")").split(",") if p.strip()]
    body = function_source(project["code"], fname)

    role_words = []
    for w in re.findall(r"[가-힣A-Za-z]{2,}", func["role"]):
        r = _root(w)
        if r not in _ROLE_STOP and r not in role_words:
            role_words.append(r)
    role_hits = [w for w in role_words if _has(t, w)]
    need = max(1, min(3, len(role_words)))
    role_score = round(45 * min(1.0, len(role_hits) / need))

    used_data = [d for d in project["blueprint"]["data"] if re.search(rf"\b{re.escape(d['name'])}\b", body)]
    data_groups = []
    for d in used_data:
        type_words = [w for w in re.findall(r"[가-힣]+|deque|set|dict", d["type"]) if w not in ("리스트", "문자열")][:2] or ["리스트"]
        names = [d["name"]] if len(d["name"]) >= 2 else []   # q 같은 한 글자 이름은 아무 글자에나 걸리므로 빼고 그릇 이름으로
        data_groups.append({"name": f"{d['name']} ({d['type'].split(' ')[0]})", "words": names + type_words})
    data_hits = [g["name"] for g in data_groups if any(_has(t, w) for w in g["words"])]
    data_score = round(20 * len(data_hits) / len(data_groups)) if data_groups else 20

    in_ok = (not params) or any(_has(t, c) for c in _INPUT_CUES) or any(_has(t, p) for p in params)
    out_ok = any(_has(t, c) for c in _RETURN_CUES)
    score = role_score + data_score + (15 if in_ok else 0) + (20 if out_ok else 0)
    if len(t) < 8:
        score = min(score, 20)

    covered, missing = [], []
    (covered if role_score >= 30 else missing).append("무슨 일을 하는지 (역할)")
    (covered if in_ok else missing).append("무엇을 받는지 (입력)")
    (covered if out_ok else missing).append("무엇을 돌려주는지 (결과)")
    for g in data_groups:
        (covered if g["name"] in data_hits else missing).append(f"{g['name']}를 쓰는 이유")

    tips = []
    if role_score < 30:
        tips.append(f"이 함수의 핵심 일을 한 문장으로 말해보세요. 힌트 단어: {', '.join(role_words[:3])}")
    if not in_ok:
        tips.append(f"'{', '.join(params)}'를 받아서 ~한다처럼 입력을 말해보세요.")
    if not out_ok:
        tips.append("마지막에 무엇을 돌려주는지(return) 꼭 말해보세요.")
    for g in data_groups:
        if g["name"] not in data_hits:
            tips.append(f"{g['name']}를 왜 쓰는지 한마디 덧붙이면 더 좋아요.")
    model = f"{func['name']}는 {func['role']}." + (f" 예를 들어 {func['io']}." if func.get("io") else "")
    if used_data:
        model += " " + " ".join(f"{d['name']}는 {d['type']}로, {d['desc']}." for d in used_data)
    return {"score": score, "passed": score >= EXPLAIN_PASS, "covered": covered, "missing": missing,
            "tips": tips[:4], "model_answer": model, "engine": "rule"}
