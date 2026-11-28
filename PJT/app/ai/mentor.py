"""
AI 깡쌤 학습 멘토링: 공부하는 도중에 질문하거나, 문제를 틀리거나, 과제가 안 풀릴 때 옆에서 도와준다.

지금은 규칙 기반(단어장 · 레슨 · 퀴즈 해설 · 과제 힌트 · 파이썬 오류 사전으로 답).
.env 에서 AI 를 켜면(app/config.py 주석 해제) 같은 상황 정보를 Qwen 에 보내 더 자연스러운 멘토링을 받고,
실패하면 규칙 기반 답으로 대체한다.

    mentor("ask", pane="pane-algo", question="큐랑 스택 차이가 뭐예요?")
    → {"message", "tips"[], "question", "actions"[{label, open{kind, id, step}}], "concept", "engine"}

event: ask(직접 질문) / quiz_wrong(퀴즈·하루 3제 오답) / task_fail(코드 과제 실패) / vocab_unknown(단어 '몰라요') / pane(창 열 때 안내)
"""
import logging
import re
from typing import Any, Dict, List, Optional

from app import config
from app.ai import client, prompts

log = logging.getLogger("kkang.ai")

# 창마다 '지금 무엇을, 어떻게 공부하면 좋은지'
PANE_GUIDE = {
    "pane-daily": ("하루 3제", "단어 1 · 알고리즘 1 · 설계 1 문제예요. 틀려도 괜찮아요. 해설을 읽고 '왜 그 답인지' 한 문장으로 말해보면 오래 기억돼요."),
    "pane-vocab": ("개념 단어장", "뜻을 보기 전에 먼저 소리 내어 설명해보고 카드를 뒤집어 보세요. 예시 코드의 결과를 손으로 먼저 예상하는 게 핵심이에요."),
    "pane-project": ("가상 프로젝트", "완성 결과부터 보고 → 구조를 예상하고 → 코드를 읽어요. 모르는 줄은 전부 이해하려 하지 말고 핵심 줄만 골라 보세요."),
    "pane-algo": ("알고리즘", "개념 → 흐름도 → 한 단계씩 따라가기 순서예요. 따라가기에서 변수 값이 어떻게 바뀌는지 종이에 적어보면 훨씬 잘 보여요."),
    "pane-ds": ("자료구조", "'무엇을 자주 하는지'(넣기·빼기·찾기)가 그릇을 정해요. 시뮬레이터에서 직접 넣고 빼보며 차이를 느껴보세요."),
    "pane-design": ("설계 시뮬레이터", "코드보다 설계 먼저! 의뢰를 읽고 '어떤 데이터가 있고, 그걸 어떤 그릇에 담을지'부터 정해보세요."),
    "pane-notes": ("오답 노트", "틀린 이유를 내 말로 한 줄 메모해두고, '다시 풀기'로 바로 확인하세요. 같은 개념을 두 번 틀리면 그 개념 레슨으로 가요."),
    "pane-coach": ("깡쌤 코치", "말로 설명하기는 '정의 → 예시 → 언제 쓰는지' 순서로 30초~1분이면 충분해요."),
    "pane-room": ("마이 룸", "오늘 학습을 하나 하면 출석이 인정돼요. 모은 코인으로 힌트권을 사두면 막힐 때 든든해요."),
}

# 파이썬 오류 → 원인 · 확인 방법
ERROR_GUIDE = {
    "IndexError": ("리스트 범위를 벗어난 칸을 읽었어요.", "인덱스는 0부터 len-1까지예요. 빈 리스트이거나 반복 범위가 한 칸 넘치지 않는지 확인해보세요."),
    "KeyError": ("딕셔너리에 없는 키를 꺼냈어요.", "'키 in 딕셔너리'로 먼저 확인하거나 get(키, 기본값)을 써보세요."),
    "TypeError": ("값의 종류(자료형)가 맞지 않는 연산을 했어요.", "print(type(값))으로 문자열·숫자·리스트 중 무엇인지 확인해보세요. 함수 인자 개수도 확인!"),
    "NameError": ("아직 만들지 않은(또는 철자가 다른) 이름을 썼어요.", "변수·함수 이름의 철자와, 그 줄보다 위에서 만들었는지 확인해보세요."),
    "SyntaxError": ("파이썬 문법이 맞지 않아요.", "콜론(:), 괄호 짝, 따옴표 짝을 확인해보세요. 오류 줄의 바로 윗줄이 원인인 경우도 많아요."),
    "IndentationError": ("들여쓰기가 맞지 않아요.", "같은 블록은 같은 칸만큼 들여써야 해요. 스페이스 4칸으로 통일해보세요."),
    "ZeroDivisionError": ("0으로 나눴어요.", "나누기 전에 개수가 0인 경우(빈 리스트 등)를 if로 먼저 처리해보세요."),
    "AttributeError": ("그 자료형에 없는 기능(메서드)을 불렀어요.", "예: 리스트에는 .add가 없고 .append가 있어요. 값의 자료형을 확인해보세요."),
    "ValueError": ("자료형은 맞지만 값이 올바르지 않아요.", "예: int('abc')처럼 바꿀 수 없는 값을 바꾸려 했는지 확인해보세요."),
    "RecursionError": ("재귀가 끝나지 않고 너무 깊어졌어요.", "멈추는 조건(기저 사례)이 있는지, 매번 문제가 작아지는지 확인해보세요."),
    "시간 초과": ("반복이 끝나지 않았거나 너무 오래 걸렸어요.", "while 조건이 언젠가 거짓이 되는지, 반복 변수가 바뀌는지 확인해보세요."),
}

# 단어장에 없는 자료구조 · 알고리즘 말 → 레슨
EXTRA_TERMS = {
    "큐": "ds_queue", "queue": "ds_queue", "deque": "ds_queue", "스택": "ds_stack", "stack": "ds_stack",
    "집합": "ds_set", "set": "ds_set", "딕셔너리": "ds_dict", "해시": "ds_dict", "리스트": "ds_list", "배열": "ds_list",
    "이진 탐색": "algo_binary", "이진탐색": "algo_binary", "선형 탐색": "algo_linear", "버블": "algo_bubble",
    "선택 정렬": "algo_selection", "재귀": "algo_recursion", "최댓값": "algo_max", "bfs": "ds_queue",
}


def _vocab():
    from app.vocab import WORDS
    return WORDS


def _lessons():
    from app.lessons import LESSONS
    return LESSONS


def _clip(text: str, n: int = 220) -> str:
    text = re.sub(r"\*\*(.+?)\*\*", r"\1", str(text or "")).strip()
    return text if len(text) <= n else text[:n].rsplit(" ", 1)[0] + "…"


def _brief(head: str, body: str) -> str:
    """한 줄 요약 + 설명 첫 문장 (채팅으로 읽기 좋은 길이)"""
    first = re.split(r"(?<=[.!?요다])\s", _clip(body, 400), maxsplit=1)[0]
    return _clip(f"{head}. {first}", 170)


def find_concepts(text: str, limit: int = 2) -> List[Dict[str, Any]]:
    """질문에서 단어장 단어 · 레슨을 찾는다 (긴 이름부터 먼저)"""
    t = (text or "").lower()
    found: List[Dict[str, Any]] = []
    seen = set()
    lessons = _lessons()
    for term, lid in sorted(EXTRA_TERMS.items(), key=lambda kv: -len(kv[0])):
        if term in t and lid not in seen and lid in lessons:
            L = lessons[lid]
            seen.add(lid)
            found.append({"kind": "lesson", "id": lid, "name": L["title"], "desc": _brief(L["summary"], L["concept"])})
    for w in _vocab():
        keys = {w["id"].lower(), w["term"].lower().replace("()", "")}
        if any(k and len(k) >= 2 and re.search(rf"(?<![a-z]){re.escape(k)}(?![a-z])", t) for k in keys) and w["id"] not in seen:
            seen.add(w["id"])
            found.append({"kind": "vocab", "id": w["id"], "name": w["term"],
                          "desc": _brief(w["meaning"], w["concept"]), "example": w.get("example", ""), "output": w.get("output", "")})
    for lid, L in lessons.items():
        if L["title"].lower() in t and lid not in seen:
            seen.add(lid)
            found.append({"kind": "lesson", "id": lid, "name": L["title"], "desc": _brief(L["summary"], L["concept"])})
    return found[:limit]


def _error_of(text: str) -> Optional[str]:
    for name in ERROR_GUIDE:
        if name.lower() in (text or "").lower():
            return name
    if re.search(r"timeout|시간 ?초과|오래 걸", text or "", re.I):
        return "시간 초과"
    return None


def _open_action(c: Dict[str, Any]) -> Dict[str, Any]:
    if c["kind"] == "vocab":
        return {"label": f"📇 '{c['name']}' 카드 보기", "open": {"kind": "vocab", "id": c["id"]}}
    return {"label": f"📘 '{c['name']}' 레슨 보기", "open": {"kind": "lesson", "id": c["id"], "step": "concept"}}


def _rule(event: str, ctx: Dict[str, Any]) -> Dict[str, Any]:
    msg, tips, actions, concept, question = "", [], [], "", ""
    pane = ctx.get("pane") or ""
    q = (ctx.get("question") or "").strip()

    if event == "quiz_wrong":
        from app.quizzes import get_quiz
        from app.learning import wrong_option_reason
        quiz = get_quiz(ctx.get("ref") or "")
        if quiz:
            choice = ctx.get("choice")
            picked = quiz["options"][choice] if isinstance(choice, int) and 0 <= choice < len(quiz["options"]) else ""
            answer = quiz["options"][quiz["answer"]]
            concept = quiz.get("concept") or ""
            msg = (f"괜찮아요, 틀리면서 배우는 거예요. " + (f"'{picked}'를 고른 이유를 떠올려 보세요. " if picked else "") +
                   f"정답은 '{answer}'예요. {_clip(quiz['explain'], 260)}")
            why = wrong_option_reason(picked, answer) if picked else ""
            if why:
                tips.append(_clip(why, 160))
            tips.append("오답 노트에 자동으로 모였어요. 내일 한 번 더 풀면 오래 기억돼요.")
            question = f"방금 개념을 친구에게 한 문장으로 설명한다면 어떻게 말할까요?"
            if quiz.get("open"):
                o = quiz["open"]
                actions.append({"label": "📘 이 개념 다시 보기", "open": {**o, "step": o.get("step") or "concept"}})

    elif event == "task_fail":
        # 과제에 적힌 단계별 힌트는 힌트권으로 여는 것이라 여기서는 주지 않는다 (오류 분석 · 디버깅 방법만)
        err = _error_of(ctx.get("error") or "")
        found = find_concepts(ctx.get("concept") or "", limit=1)
        parts = []
        if err:
            what, how = ERROR_GUIDE[err]
            parts.append(f"{err}: {what} {how}")
            concept = err
        else:
            parts.append("코드는 실행됐지만 몇몇 테스트의 결과가 달라요. 틀린 테스트의 '기대값'과 '내 결과'를 나란히 놓고 어디서 달라지는지 보세요.")
        for c in found:
            parts.append(f"관련 개념 '{c['name']}': {c['desc']}")
            actions.append(_open_action(c))
            concept = concept or c["name"]
        msg = " ".join(parts)
        tips = ["작은 입력(빈 리스트, 원소 1개)으로 손으로 먼저 따라가 보세요.", "print()로 반복 중간의 변수 값을 찍어보면 어디서 달라지는지 보여요.",
                "그래도 막히면 과제 아래 💡 단계별 힌트를 열어보세요."]
        question = "기대값과 내 결과가 처음 달라지는 건 어느 줄에서일까요?"

    elif event == "vocab_unknown":
        from app.vocab import WORDS_BY_ID
        w = WORDS_BY_ID.get(ctx.get("word_id") or "")
        if w:
            concept = w["term"]
            msg = f"'{w['term']}'은(는) {w['meaning']}. {_clip(w['concept'], 200)}"
            if w.get("example"):
                tips.append(f"이 코드의 결과를 먼저 예상해보세요: {w['example']}  →  정답: {w.get('output', '')}")
            tips.append("뜻을 소리 내어 한 번 말하고 다음 카드로 넘어가면 기억에 잘 남아요.")

    if event == "ask" or (not msg and q):
        err = _error_of(q)
        found = find_concepts(q)
        parts = []
        if err:
            what, how = ERROR_GUIDE[err]
            parts.append(f"{err}는 {what} {how}")
            concept = err
        for c in found:
            parts.append(f"'{c['name']}': {c['desc']}")
            if c.get("example"):
                tips.append(f"예시: {c['example']}  →  {c.get('output', '')}")
            actions.append(_open_action(c))
            concept = concept or c["name"]
        if parts:
            msg = " ".join(parts)
            question = "이 설명을 내 말로 한 문장으로 바꿔 말해볼까요?"
        else:
            guide = PANE_GUIDE.get(pane)
            msg = ("좋은 질문이에요! 제가 바로 찾을 수 있는 개념 이름이 없어서, 조금만 더 구체적으로 알려주세요. "
                   "막힌 코드 줄, 오류 메시지, 헷갈리는 단어(예: 리스트, for, 딕셔너리)를 함께 적어주면 정확히 도와줄게요.")
            if guide:
                tips.append(f"{guide[0]} 공부 팁: {guide[1]}")

    if not msg:  # pane 안내
        guide = PANE_GUIDE.get(pane, ("코드깡", "모르는 게 생기면 언제든 아래에 질문해주세요."))
        msg = f"{guide[0]} 창이에요. {guide[1]}"
        question = ""

    return {"message": msg, "tips": tips[:3], "question": question, "actions": actions[:3],
            "concept": concept, "engine": "rule"}


def _situation(event: str, ctx: Dict[str, Any], rule: Dict[str, Any]) -> str:
    label = PANE_GUIDE.get(ctx.get("pane") or "", ("", ""))[0]
    lines = [f"화면: {label or ctx.get('pane') or '알 수 없음'}", f"상황 종류: {event}"]
    if ctx.get("error"):
        lines.append(f"오류/채점 결과: {str(ctx['error'])[:800]}")
    if ctx.get("code"):
        lines.append(f"학습자 코드:\n```python\n{str(ctx['code'])[:2500]}\n```")
    lines.append(f"참고 자료(규칙 기반 설명): {rule['message']}")
    return "\n".join(lines)


def mentor(event: str, **ctx) -> Dict[str, Any]:
    rule = _rule(event, ctx)
    if not config.AI.llm_enabled or event == "pane":
        return rule
    try:
        data = client.chat_json(prompts.mentor_messages(_situation(event, ctx, rule), ctx.get("question") or ""), max_tokens=500)
        message = str(data.get("message") or "").strip()
        if not message:
            raise client.AIError("빈 답변")
        tips = [str(t).strip()[:200] for t in (data.get("tips") or []) if str(t).strip()][:3]
        return {**rule, "message": message[:900], "tips": tips or rule["tips"],
                "question": str(data.get("question") or "").strip()[:200], "engine": f"llm:{config.AI.model}"}
    except client.AIError as exc:
        log.info("AI 멘토링 실패 → 규칙 기반: %s", exc)
        return {**rule, "engine": "rule (AI 연결 실패로 대체)"}
