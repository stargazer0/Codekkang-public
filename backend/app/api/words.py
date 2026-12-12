"""Authenticated v0.5 vocabulary, wrong-note and speech endpoints."""

from datetime import datetime, timedelta, timezone
import json
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt
from starlette.concurrency import run_in_threadpool

from .. import words_speech as speech
from ..database import transaction
from ..words import LABELS, MASTERED_BOX, cards, private_card, progress, require_word, save_status, word_quiz
from ..words_notes import save_memo, wrong_notes
from .auth import MUTATION_ERRORS, UNAUTHORIZED, SessionToken, current_learner, mutation, require_token


router = APIRouter(prefix="/api", responses=UNAUTHORIZED | {503: {"description": "Service unavailable"}})


class _Request(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class AddWord(_Request):
    term: str = Field(min_length=1, max_length=40)
    meaning: str = Field(default="", max_length=200)
    note: str = Field(default="", max_length=500)
    source: str = Field(default="", max_length=512)


class ReviewWord(_Request):
    known: StrictBool


class Memo(_Request):
    memo: str = Field(max_length=2000)


class Speech(_Request):
    topic_id: str = Field(min_length=1, max_length=64)
    transcript: str = Field(min_length=2, max_length=4000, repr=False)
    duration_sec: StrictInt = Field(default=0, ge=0, le=86400)


@router.get("/vocab")
def vocabulary(token: SessionToken) -> dict:
    from ..study import today

    digest = require_token(token)
    with transaction() as cursor:
        user = current_learner(cursor, digest)
        words = list(cards(cursor, user.id, misses=True).values())
    used = {word["cat"] for word in words}
    categories = {key: val for key, val in LABELS.items() if key in used}
    for key in sorted(used - LABELS.keys()):
        categories[key] = key
    return {"categories": categories, "words": words, "mastered_box": MASTERED_BOX, "today": today()}


@router.get("/vocab/lookup")
def lookup(token: SessionToken, q: str = Query(max_length=100)) -> dict:
    digest = require_token(token)
    with transaction() as cursor:
        user = current_learner(cursor, digest)
        words = cards(cursor, user.id)
        term = q.strip().casefold()
        return {"match": next((w for w in words.values() if w["term"].casefold() == term), None)}


def _check_duplicate(cursor, user_id, term):
    cursor.execute("""
        SELECT term FROM word_cards WHERE user_id=%s AND category='mine'
    """, (user_id,))
    if any(name.casefold() == term.casefold() for name, in cursor.fetchall()):
        raise HTTPException(409, "이미 내 단어장에 있는 단어예요.")


def _existing_meaning(digest, term):
    with transaction() as cursor:
        user = current_learner(cursor, digest)
        _check_duplicate(cursor, user.id, term)
        return next((w["meaning"] for w in cards(cursor, user.id).values()
                     if w["term"].casefold() == term.casefold()), "")


def _save_word(digest, body, meaning, generated):
    with transaction() as cursor:
        user = current_learner(cursor, digest, lock=True)
        _check_duplicate(cursor, user.id, body.term)
        word_id = "mine-" + uuid4().hex
        cursor.execute("""
            INSERT INTO word_cards(user_id,word_id,category,term,meaning,note,source)
            VALUES (%s,%s,'mine',%s,%s,%s,%s)
        """, (user.id, word_id, body.term, meaning, body.note, body.source))
        created = datetime.now(timezone(timedelta(hours=9))).replace(tzinfo=None)
        word = private_card(word_id, body.term, meaning, body.note, body.source, created)
        return {"word": word, "generated": generated}


@router.post("/vocab/custom", dependencies=mutation, responses=MUTATION_ERRORS | {409: {"description": "Duplicate word"}})
async def add_word(body: AddWord, token: SessionToken) -> dict:
    digest = require_token(token)
    meaning = body.meaning or await run_in_threadpool(_existing_meaning, digest, body.term)
    # Never hold a database lock over a model request. Send only the chosen term.
    generated = not meaning
    if generated:
        meaning = await speech.generate_meaning(body.term)
    return await run_in_threadpool(_save_word, digest, body, meaning, generated)


@router.delete("/vocab/custom/{word_id}", dependencies=mutation, responses=MUTATION_ERRORS)
def delete_word(word_id: str, token: SessionToken) -> dict:
    digest = require_token(token)
    with transaction() as cursor:
        user = current_learner(cursor, digest, lock=True)
        cursor.execute("""
            DELETE FROM word_cards WHERE user_id=%s AND word_id=%s AND category='mine'
        """, (user.id, word_id))
        if not cursor.rowcount:
            raise HTTPException(404, "내 단어를 찾을 수 없어요.")
    return {"success": True}


def _first_success(cursor, user_id, kind, ref):
    cursor.execute("""
        SELECT 1 FROM study_events WHERE user_id=%s AND kind=%s AND ref=%s AND correct=1 LIMIT 1
    """, (user_id, kind, ref))
    return not cursor.fetchone()


@router.post("/vocab/{word_id}/review", dependencies=mutation, responses=MUTATION_ERRORS)
def review_word(word_id: str, body: ReviewWord, token: SessionToken) -> dict:
    from ..study import record, today

    digest = require_token(token)
    with transaction() as cursor:
        user = current_learner(cursor, digest, lock=True)
        word = require_word(cards(cursor, user.id), word_id)
        status = "MEMORIZED" if body.known else "REVIEW"
        first = (body.known and (word["progress"] or {}).get("box") != MASTERED_BOX
                 and _first_success(cursor, user.id, "vocab", word_id))
        save_status(cursor, user.id, word, status)
        reward = record(cursor, user, kind="vocab", menu="vocab", ref=word_id, title=word["term"],
                        correct=True if body.known else None, exp=3 if first else 0)
        return {"success": True, "word_id": word_id, "first_mastered": first, **reward,
                **progress(status, today().isoformat())}


@router.get("/vocab/{word_id}/quiz")
def vocabulary_quiz(word_id: str, token: SessionToken) -> dict:
    from ..study import today

    digest = require_token(token)
    with transaction() as cursor:
        user = current_learner(cursor, digest)
        return word_quiz(cards(cursor, user.id), word_id, user.id, today())


def check_vocab_quiz(cursor, learner, ref, choice):
    """Called by the shared quiz endpoint inside the locked learner transaction."""
    from ..study import record, today

    words = cards(cursor, learner.id)
    _, _, suffix = ref.partition(":")
    word_id = suffix.partition(":")[0]
    quiz = word_quiz(words, word_id, learner.id, today())
    if ref != quiz["ref"]:
        raise HTTPException(409, "단어 또는 보기가 바뀌었어요. 문제를 새로 불러와 주세요.")
    if type(choice) is not int or not 0 <= choice < len(quiz["options"]):
        raise HTTPException(422, "보기 번호를 확인해 주세요.")
    word = words[word_id]
    answer = quiz["options"].index(word["term"])
    explain = "\n\n".join(filter(None, (word["meaning"], word["concept"])))
    correct = answer == choice
    key = f"vocab:{word_id}"
    first = correct and _first_success(cursor, learner.id, "quiz", key)
    data = {"open": {"kind": "vocab", "id": word_id}, "why": explain, "detail": {
        "kind": "quiz", "question": quiz["question"], "picked": quiz["options"][choice],
        "answer": word["term"], "why": explain,
    }}
    reward = record(cursor, learner, kind="quiz", menu="vocab", ref=key,
                    title="단어 퀴즈 · " + word["term"], correct=correct,
                    concept=word["term"], exp=5 if first else 0, data=data)
    return {"correct": correct, "answer": answer, "explain": explain, "first_clear": first, **reward}


@router.get("/wrong-notes")
def notes(token: SessionToken) -> list[dict]:
    digest = require_token(token)
    with transaction() as cursor:
        user = current_learner(cursor, digest)
        return wrong_notes(cursor, user.id)


@router.post("/wrong-notes/{note_id}/memo", dependencies=mutation, responses=MUTATION_ERRORS)
def note_memo(note_id: str, body: Memo, token: SessionToken) -> dict:
    digest = require_token(token)
    with transaction() as cursor:
        user = current_learner(cursor, digest, lock=True)
        save_memo(cursor, user.id, note_id, body.memo)
    return {"success": True}


@router.get("/speech/topics")
def speech_topics(token: SessionToken) -> dict:
    digest = require_token(token)
    with transaction() as cursor:
        user = current_learner(cursor, digest)
        return speech.topic_list(cursor, user.id)


@router.get("/speech/history")
def speech_history(token: SessionToken, topic_id: str = Query(default="", max_length=64)) -> list[dict]:
    digest = require_token(token)
    with transaction() as cursor:
        user = current_learner(cursor, digest)
        cursor.execute("""
            SELECT id, topic_id, topic_title, transcript, duration_sec, result_json,
                   TIMESTAMPADD(HOUR,9,created_at)
            FROM speech_answers WHERE user_id=%s AND (%s='' OR topic_id=%s)
            ORDER BY id DESC
        """, (user.id, topic_id, topic_id))
        return [{**json.loads(raw), "id": key, "topic_id": topic, "topic_title": title,
                 "transcript": text, "duration_sec": duration, "created_at": created}
                for key, topic, title, text, duration, raw, created in cursor.fetchall()]


def _previous_score(digest, body):
    with transaction() as cursor:
        user = current_learner(cursor, digest)
        if body.topic_id not in speech.TOPICS:
            raise HTTPException(404, "설명 주제를 찾을 수 없어요.")
        cursor.execute("""
            SELECT result_json FROM speech_answers
            WHERE user_id=%s AND topic_id=%s AND BINARY transcript=BINARY %s
            ORDER BY id DESC LIMIT 1
        """, (user.id, body.topic_id, body.transcript))
        row = cursor.fetchone()
        if row:
            value = json.loads(row[0])
            if value.get("engine") == "ai" and value.get("model_answer") == speech.TOPICS[body.topic_id]["model_answer"]:
                return value
    return None


def _record_speech(digest, body, result):
    from ..study import record

    topic = speech.TOPICS[body.topic_id]
    with transaction() as cursor:
        user = current_learner(cursor, digest, lock=True)
        cursor.execute("""
            SELECT MAX(score) FROM speech_answers WHERE user_id=%s AND topic_id=%s
        """, (user.id, body.topic_id))
        best = cursor.fetchone()[0]
        result["wpm"] = round(result["words"] * 60 / body.duration_sec) if body.duration_sec else None
        cursor.execute("""
            INSERT INTO speech_answers(user_id,topic_id,topic_title,transcript,duration_sec,score,result_json)
            VALUES (%s,%s,%s,%s,%s,%s,%s)
        """, (user.id, body.topic_id, topic["title"], body.transcript, body.duration_sec,
              result["score"], json.dumps(result, ensure_ascii=False)))
        passed = result["score"] >= 75
        reward = record(cursor, user, kind="speech", menu="vocab", ref=body.topic_id,
                        title=topic["title"], correct=passed, concept=topic["title"],
                        data={"score": result["score"]}, exp=15 if passed and (best or 0) < 75 else 0)
        return {**result, "best_before": best, **reward}


@router.post("/speech/evaluate", dependencies=mutation, responses=MUTATION_ERRORS)
async def evaluate_speech(body: Speech, token: SessionToken) -> dict:
    digest = require_token(token)
    cached = await run_in_threadpool(_previous_score, digest, body)
    result = cached or await speech.score(speech.TOPICS[body.topic_id], body.transcript)
    return await run_in_threadpool(_record_speech, digest, body, result)
