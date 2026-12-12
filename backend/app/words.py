"""Learner-scoped cards and progress shared by the portal, quizzes and dashboard."""

from datetime import timedelta
from hashlib import sha256
import json

from fastapi import HTTPException

from .concept_catalog import concept_section, vocabulary_term
from .history import load_recent_misses


LABELS = {
    "python": "파이썬 기초", "structures": "자료구조", "algorithms": "알고리즘",
    "techniques": "문제 풀이 기법", "other": "기타", "mine": "내 단어",
}
SOURCES = {
    "quiz": "퀴즈", "task": "코드 과제", "design": "설계", "daily": "하루 3제",
    "studio": "AI 맞춤 프로젝트", "coursework": "개념 연습", "project": "가상 프로젝트",
}
MASTERED_BOX = 3


def progress(status, date):
    if status == "MEMORIZED":
        return {"box": MASTERED_BOX, "next_review": "9999-12-31"}
    if status == "REVIEW":
        return {"box": 1, "next_review": date}
    return None


def _entry(item):
    summary = item.get("summary")
    return {
        "id": item["id"], "term": item["term"], "cat": item["category"] or "other",
        "meaning": summary or item["meaning"], "concept": item["meaning"] if summary else "",
        "example": item.get("example", ""), "output": "", "progress": None,
    }


def private_card(word_id, term, meaning, note, source, created, custom=True):
    return {
        "id": word_id, "term": term, "meaning": meaning, "concept": note, "custom": custom,
        "cat": "mine" if custom else "other", "source": source, "created_at": created,
        "example": "", "output": "", "progress": None,
    }


def _wrong(word, count, when, kind):
    wrong = word.setdefault("wrong", {"count": 0, "last_at": "", "sources": []})
    wrong["count"] += count
    if when:
        wrong["last_at"] = max(wrong["last_at"], when.isoformat())
    label = SOURCES.get(kind, "퀴즈")
    if label not in wrong["sources"]:
        wrong["sources"].append(label)


def _with_misses(cursor, user_id, words):
    # Include the existing project review feed, even for accounts predating study_events.
    from .api.insights import REVIEW_LIMIT

    by_term = {word["term"]: word for word in words.values() if not word.get("custom")}
    for miss in load_recent_misses(cursor, user_id, REVIEW_LIMIT):
        word = words.get(miss.concept.id) or by_term.get(miss.concept.term)
        if word:
            when = miss.attempted_at
            _wrong(word, 1, when.replace(tzinfo=None) + timedelta(hours=9) if when else None, "project")
    cursor.execute("""
        SELECT concept, kind, COUNT(*), MAX(created_at)
        FROM study_events WHERE user_id=%s AND correct=0
            AND kind IN ('quiz','task','daily','design','coursework','studio')
        GROUP BY concept, kind
    """, (user_id,))
    for term, kind, count, when in cursor.fetchall():
        if term in by_term:
            _wrong(by_term[term], count, when, kind)


def cards(cursor, user_id, *, misses=False):
    from .admin_content import content_items
    from .study import today

    date = today().isoformat()
    words = {item["id"]: _entry(item) for item in content_items(cursor, "concepts")}
    cursor.execute("""
        SELECT v.concept_id, c.title, c.description, v.status
        FROM user_vocabulary v JOIN concepts c ON c.concept_id=v.concept_id
        WHERE v.user_id=%s AND NOT EXISTS (
            SELECT 1 FROM admin_content a WHERE a.kind='concepts'
            AND a.item_id=v.concept_id AND a.document IS NULL
        )
    """, (user_id,))
    for word_id, title, description, status in cursor.fetchall():
        # A legacy project can have a saved card outside the published curriculum.
        word = words.setdefault(word_id, _entry({
            "id": word_id, "term": title, "category": concept_section(word_id, title),
            "meaning": description,
        }))
        word["progress"] = progress(status, date)

    cursor.execute("""
        SELECT word_id, category, term, meaning, note, source, status,
               TIMESTAMPADD(HOUR,9,created_at)
        FROM word_cards WHERE user_id=%s ORDER BY created_at DESC, word_id
    """, (user_id,))
    own = {}
    for word_id, category, term, meaning, note, source, status, created in cursor.fetchall():
        if category == "managed":
            if word_id in words:
                words[word_id]["progress"] = progress(status, date)
        else:
            word = private_card(word_id, term, meaning, note, source, created, category == "mine")
            word["progress"] = progress(status, date)
            own[word_id] = word
    words = {**own, **words}
    if misses:
        _with_misses(cursor, user_id, words)
    return words


def vocab_totals(cursor, user_id):
    words = cards(cursor, user_id)
    boxes = [(w["progress"] or {}).get("box") for w in words.values()]
    return {"total": len(words), "mastered": boxes.count(MASTERED_BOX), "due": boxes.count(1)}


def require_word(words, word_id):
    if word_id not in words:
        raise HTTPException(404, "단어를 찾을 수 없어요.")
    return words[word_id]


def save_status(cursor, user_id, word, status):
    word_id = word["id"]
    if word_id.startswith(("managed-", "missed-", "mine-")):
        cursor.execute("SELECT 1 FROM word_cards WHERE user_id=%s AND word_id=%s", (user_id, word_id))
        if cursor.fetchone():
            cursor.execute("UPDATE word_cards SET status=%s WHERE user_id=%s AND word_id=%s",
                           (status, user_id, word_id))
            return
        category = word_id.split("-", 1)[0]
        cursor.execute("""
            INSERT INTO word_cards(user_id,word_id,category,term,meaning,note,source,status)
            VALUES (%s,%s,%s,%s,%s,'','',%s)
        """, (user_id, word_id, category, word["term"], word["meaning"], status))
    else:
        if word["progress"]:
            cursor.execute("UPDATE user_vocabulary SET status=%s WHERE user_id=%s AND concept_id=%s",
                           (status, user_id, word_id))
            return
        if not vocabulary_term(cursor, word_id):
            raise HTTPException(404, "단어를 찾을 수 없어요.")
        cursor.execute("""
            INSERT INTO user_vocabulary(user_id, concept_id, status) VALUES (%s,%s,%s)
        """, (user_id, word_id, status))


def mark_wrong(cursor, user_id, concept, data):
    """Called after recording a miss, while the learner lock is held."""
    if not isinstance(concept, str) or not concept.strip() or len(concept) > 255:
        return []
    word = next((w for w in cards(cursor, user_id).values()
                 if not w.get("custom") and w["term"] == concept), None)
    if not word:
        # Keep lesson-specific concepts private. Never publish code or learner text.
        why = (data or {}).get("why") or "오답 노트에서 관련 문제와 해설을 다시 확인해 보세요."
        word_id = "missed-" + sha256(concept.encode()).hexdigest()[:48]
        word = private_card(word_id, concept, str(why)[:1000], "", "", None, False)
    save_status(cursor, user_id, word, "REVIEW")
    cursor.execute("""
        SELECT COUNT(*) FROM study_events WHERE user_id=%s AND concept=%s AND correct=0
    """, (user_id, concept))
    count = cursor.fetchone()[0]
    return [{"id": word["id"], "term": concept, "is_new": count == 1, "wrong_count": count}]


def word_quiz(words, word_id, user_id, date):
    """Rebuild the same options on submission. Reject stale or changed quizzes."""
    word = require_word(words, word_id)
    if word.get("custom"):
        raise HTTPException(404, "내 단어는 카드에서 복습해 주세요.")
    seed = f"{user_id}:{date}:{word_id}:"

    def key(term):
        return sha256((seed + term).encode()).digest()

    others = {w["term"]: w["cat"] for w in words.values()
              if not w.get("custom") and w["term"] != word["term"]}
    choices = sorted(others, key=lambda t: (others[t] != word["cat"], key(t)))[:3]
    if len(choices) < 3:
        raise HTTPException(409, "퀴즈를 만들 단어가 부족해요.")
    options = sorted([*choices, word["term"]], key=lambda t: key("option:" + t))
    fingerprint = key(json.dumps([word["meaning"], options, word["term"]]))[:8].hex()
    return {
        "ref": f"vocab:{word_id}:{fingerprint}", "title": "단어장 퀴즈",
        "question": f'다음 뜻에 맞는 것은? — "{word["meaning"]}"', "options": options, "code": "",
    }
