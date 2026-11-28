"""
모든 객관식 문제를 하나의 주소(ref)로 찾는다. 채점은 항상 서버에서 한다.

ref 형식
- vocab:<단어 id>            개념 단어장 퀴즈 (뜻 → 명령어 고르기)
- lesson:<레슨 id>:<번호>     알고리즘 / 자료구조 레슨 퀴즈
- design:<시나리오 id>:<번호>  설계 시뮬레이터의 결정 문제

하루 3제: 날짜마다 단어 1 + 알고리즘·자료구조 1 + 설계 1 문제를 고정으로 고른다 (출근길 5분 루틴).
"""
import hashlib
from typing import Dict, Any, List, Optional

from app.vocab import WORDS, WORDS_BY_ID, vocab_quiz
from app.lessons import LESSONS
from app.design_sim import SCENARIOS, SCENARIOS_BY_ID


def get_quiz(ref: str) -> Optional[Dict[str, Any]]:
    """{question, options, answer, explain, title, concept, open: {kind, id}} 또는 None"""
    parts = (ref or "").split(":")
    if parts[0] == "vocab" and len(parts) == 2:
        q = vocab_quiz(parts[1])
        if q:
            return {**q, "title": f"단어장 · {WORDS_BY_ID[parts[1]]['term']}", "open": {"kind": "vocab", "id": parts[1]}}
    elif parts[0] in ("lesson", "design") and len(parts) == 3 and parts[2].isdigit():
        idx = int(parts[2])
        if parts[0] == "lesson":
            lesson = LESSONS.get(parts[1])
            items = lesson["quiz"] if lesson else []
            title = lesson and f"{'알고리즘' if lesson['mode'] == 'algo' else '자료구조'} · {lesson['title']}"
            open_ = {"kind": "lesson", "id": parts[1]}
        else:
            lesson = SCENARIOS_BY_ID.get(parts[1])
            items = lesson["decisions"] if lesson else []
            title = lesson and f"설계 · {lesson['title']}"
            open_ = {"kind": "design", "id": parts[1]}
        if lesson and idx < len(items):
            q = items[idx]
            return {"question": q["question"], "options": q["options"], "answer": q["answer"],
                    "explain": q["explain"], "title": title, "concept": lesson["title"],
                    "code": q.get("code", ""), "open": open_}
    return None


def public_quiz(ref: str) -> Optional[Dict[str, Any]]:
    q = get_quiz(ref)
    if not q:
        return None
    return {"ref": ref, "question": q["question"], "options": q["options"], "title": q["title"], "code": q.get("code", "")}


def _seed(text: str) -> int:
    return int(hashlib.md5(text.encode()).hexdigest(), 16)


def daily_refs(date_str: str) -> List[str]:
    seed = _seed("daily:" + date_str)
    lesson_refs = [f"lesson:{lid}:{i}" for lid, l in LESSONS.items() for i in range(len(l["quiz"]))]
    design_refs = [f"design:{s['id']}:{i}" for s in SCENARIOS for i in range(len(s["decisions"]))]
    return [
        f"vocab:{WORDS[seed % len(WORDS)]['id']}",
        lesson_refs[(seed // 7) % len(lesson_refs)],
        design_refs[(seed // 131) % len(design_refs)],
    ]
