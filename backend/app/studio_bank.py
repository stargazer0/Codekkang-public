"""Reusable, independently reviewed Studio problems. Only neutral prompts qualify."""

from itertools import zip_longest
import json
import unicodedata
from uuid import UUID

from . import studio_rotation
from .database import transaction
from .interest_projects import THEMES
from .integrations import coursework_cpython
from .learning_hints import safe_hints
from .studio_interest import candidate_topics


# Exact public labels only. Never classify free-form user text by substring.
TOPICS = frozenset(word for words, *_ in THEMES for word in words) | {
    "지하철 길찾기", "음악 플레이리스트", "가계부", "날씨 알림", "도서관 대출 관리",
    "식당 웨이팅 줄", "영화 추천", "운동 기록", "쇼핑몰 장바구니", "메신저 채팅",
    "학점 계산기", "택배 배송 추적", "일정 관리", "주식 차트",
}
PER_TOPIC_LIMIT = 72
IDLE_TARGET = 36
TOPIC_COOLDOWN_SECONDS = 960
_META = {"request_id", "titleReviewId", "reviewId", "operationKey", "model",
         "elapsed_sec", "cold_start", "retried", "attempts"}
_CARD = {"version", "kind", "title", "summary", "themeInterest", "reason", "steps", "scenarios", "generation"}
_STEP = {"title", "instructions", "starterCode", "functionName", "cases"}


def neutral_prompt(interest, weak):
    # Even another slot in the same batch can affect the pair review.
    return not weak and all(unicodedata.normalize("NFC", t.strip()) in TOPICS for t in interest.split(","))


def schedule(cursor, interest, level):
    """Track public topic demand without storing an account or a combination of topics."""
    for topic in sorted({unicodedata.normalize("NFC", t.strip()) for t in interest.split(",")} & TOPICS):
        cursor.execute("INSERT IGNORE INTO studio_ai_topics (topic,learner_level) VALUES (%s,%s)",
                       (topic, level))


def claim_topic():
    """Reserve one low-priority attempt. A crash or a failed review leaves a bounded cooldown."""
    with transaction() as cursor:
        cursor.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")
        cursor.execute("""
            SELECT t.topic,t.learner_level FROM studio_ai_topics t
            WHERE t.next_attempt<=UTC_TIMESTAMP(6)
              AND NOT EXISTS (SELECT 1 FROM studio_candidate_pools WHERE job_status='queued')
              AND (SELECT COUNT(*) FROM studio_ai_bank b
                   WHERE b.topic=t.topic AND b.learner_level=t.learner_level)<%s
            ORDER BY t.next_attempt,t.topic,t.learner_level LIMIT 1 FOR UPDATE SKIP LOCKED
        """, (IDLE_TARGET,))
        row = cursor.fetchone()
        if row is None:
            return None
        topic, level = row
        cursor.execute("""
            UPDATE studio_ai_topics SET next_attempt=TIMESTAMPADD(SECOND,%s,UTC_TIMESTAMP(6))
            WHERE topic=%s AND learner_level=%s
        """, (TOPIC_COOLDOWN_SECONDS, topic, level))
        if topic not in TOPICS:
            return None
        cursor.execute("SELECT snapshot_json FROM studio_ai_bank WHERE topic=%s AND learner_level=%s", row)
        cards = (json.loads(raw) for raw, in cursor.fetchall())
        excluded = {key for card in cards if _eligible(card) for key in studio_rotation._card_keys(card)}
        return topic, level, excluded


def save_public(level, card):
    with transaction() as cursor:
        return offer(cursor, level, card)


def _valid_step(step):
    return (isinstance(step, dict) and set(step) == _STEP
            and all(isinstance(step[k], str) and step[k].strip() for k in _STEP - {"cases"})
            and isinstance(step["cases"], list) and bool(step["cases"])
            and all(isinstance(c, dict) and set(c) == {"args", "output"} and isinstance(c["args"], list)
                    for c in step["cases"]))


def _eligible(card):
    if (not isinstance(card, dict) or set(card) - {"hints", "runner_version"} != _CARD
            or card["version"] != 3 or card["kind"] != "progressive"):
        return False
    if "runner_version" in card and card["runner_version"] != coursework_cpython.VERSION:
        return False
    # Old reviewed cards have no hints. New cards carry only the vetted public string.
    if "hints" in card and card["hints"] != safe_hints(card["hints"]):
        return False
    if not all(isinstance(card[k], str) and card[k].strip() for k in ("title", "summary", "themeInterest", "reason")):
        return False
    if card["themeInterest"] not in TOPICS or "최근 복습한" in card["reason"]:
        return False
    meta = card.get("generation")
    if (not isinstance(meta, dict) or set(meta) - _META
            or not isinstance(meta.get("operationKey"), str) or not 1 <= len(meta["operationKey"]) <= 64):
        return False
    try:
        ids = {UUID(meta[key]) for key in ("request_id", "titleReviewId", "reviewId")}
        return (len(ids) == 3 and isinstance(card["steps"], list) and len(card["steps"]) == 3
                and all(_valid_step(s) for s in card["steps"]) and len(card["steps"][-1]["cases"]) >= 3
                and isinstance(card["scenarios"], list) and len(card["scenarios"]) == 1
                and isinstance(card["scenarios"][0], dict) and set(card["scenarios"][0]) == {"input", "output"})
    except (AttributeError, KeyError, TypeError, ValueError):
        return False


def offer(cursor, level, card):
    """Called only after runner checks and both reviews, never on learner submissions."""
    if not _eligible(card):
        return False
    topic = card["themeInterest"]
    meta = card["generation"]
    cursor.execute("SELECT COUNT(*) FROM studio_ai_bank WHERE topic=%s AND learner_level=%s", (topic, level))
    if cursor.fetchone()[0] >= PER_TOPIC_LIMIT:
        return False
    # Immutable first copy wins if different workers review the same operation.
    cursor.execute("""
        INSERT IGNORE INTO studio_ai_bank (topic,learner_level,request_id,operation_key,snapshot_json)
        VALUES (%s,%s,%s,%s,%s)
    """, (topic, level, meta["request_id"], meta["operationKey"],
          json.dumps(card, ensure_ascii=False, allow_nan=False)))
    return cursor.rowcount == 1


def record_exposure(cursor, user_id, card):
    """Also remember a bank problem first served from its creator's private buffer."""
    request_id = card.get("generation", {}).get("request_id")
    if request_id:
        cursor.execute("""
            INSERT INTO studio_ai_seen (user_id,request_id)
            SELECT %s,request_id FROM studio_ai_bank WHERE request_id=%s
        """, (user_id, request_id))


def unseen_private(cursor, user_id, cards):
    # An explicit single-topic round can serve a public copy before the
    # learner opens their saved multi-topic buffer. Never replay its twin.
    keys = [c["generation"]["request_id"] for c in cards if c.get("generation", {}).get("request_id")]
    if not keys:
        return cards
    placeholders = ",".join(["%s"] * len(keys))
    cursor.execute(f"SELECT request_id FROM studio_ai_seen WHERE user_id=%s AND request_id IN ({placeholders})",
                   (user_id, *keys))
    seen = {key for key, in cursor.fetchall()}
    return [c for c in cards if c.get("generation", {}).get("request_id") not in seen]


def supplement(cursor, user_id, interest, level, seed, history, private, count):
    if len(private) >= count:
        return private
    topics = candidate_topics(interest, seed, interest.count(",") + 1)
    groups = {t: [] for t in topics if t in TOPICS}
    if not groups:
        return private
    placeholders = ",".join(["%s"] * len(groups))
    cursor.execute(f"""
        SELECT b.topic,b.request_id,b.operation_key,b.snapshot_json FROM studio_ai_bank b
        WHERE b.learner_level=%s AND b.topic IN ({placeholders})
          AND NOT EXISTS (SELECT 1 FROM studio_ai_seen s
                          WHERE s.user_id=%s AND s.request_id=b.request_id)
        ORDER BY b.id
    """, (level, *groups, user_id))
    for topic, key, operation, raw in cursor.fetchall():
        card = json.loads(raw)
        if (_eligible(card) and card["themeInterest"] == topic
                and card["generation"]["request_id"] == key and card["generation"]["operationKey"] == operation):
            groups[topic].append(card)
    # Round-robin topics, skipping any conflicts with recent or private cards.
    candidates = [c for row in zip_longest(*groups.values()) for c in row if c is not None]
    return studio_rotation.take_fresh(private + candidates, history, count)[0]
