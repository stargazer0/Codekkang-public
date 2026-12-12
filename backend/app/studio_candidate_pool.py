"""Private Studio candidate preparation and durable reroll state."""

import asyncio
from dataclasses import dataclass
import json
import logging
from uuid import uuid4

from starlette.concurrency import run_in_threadpool

from . import studio_content, studio_rotation
from .database import DatabaseUnavailable, transaction
from .history import load_recent_misses
from .integrations.coursework_ai import CourseworkError, configured_client


VISIBLE_COUNT = 3
POOL_SIZE = 6
FAILED_PREPARATION_COOLDOWN_SECONDS = 60
log = logging.getLogger("uvicorn.error")


def _json(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False)


def _fallback(interest, level, seed):
    from .studio_pool_fallback import fallback_candidates

    return fallback_candidates(interest, level, seed)


def level_for_user(cursor, user_id):
    from .level_check import read_result

    result = read_result(cursor, user_id)
    return "INTERMEDIATE" if result and result["qualified"] else "BEGINNER"


def _queue(cursor, user_id, interest, level, existing):
    pool_id = str(uuid4())
    fallback = _fallback(interest, level, pool_id)
    values = pool_id, interest, level, _json(fallback)
    if existing:
        cursor.execute("""
            UPDATE studio_candidate_pools
            SET pool_id=%s, interest=%s, learner_level=%s, fallback_json=%s, ai_json=NULL,
                job_status='queued', lease_token=NULL, lease_until=NULL, queued_at=UTC_TIMESTAMP(6)
            WHERE user_id=%s
        """, (*values, user_id))
    else:
        cursor.execute("""
            INSERT INTO studio_candidate_pools(user_id,pool_id,interest,learner_level,fallback_json)
            VALUES (%s,%s,%s,%s,%s)
        """, (user_id, *values))
    return fallback


@dataclass
class Preparation:
    interest: str
    level: str
    fallback: list | None
    ai: list
    retry_due: bool
    status: str


def _read_preparation(cursor, user_id):
    cursor.execute("""
        SELECT interest,learner_level,fallback_json,ai_json,
               job_status='failed' AND queued_at<=TIMESTAMPADD(SECOND,%s,UTC_TIMESTAMP(6)),job_status
        FROM studio_candidate_pools WHERE user_id=%s FOR UPDATE
    """, (-FAILED_PREPARATION_COOLDOWN_SECONDS, user_id))
    row = cursor.fetchone()
    if row is None:
        return None
    interest, level, fallback, ai, due, status = row
    return Preparation(interest, level, json.loads(fallback) if fallback else None,
                       json.loads(ai) if ai else [], due, status)


def _needs_new_pool(prepared, interest, level):
    if not prepared or (prepared.interest, prepared.level) != (interest, level):
        return True
    # Retire old unthemed snapshots without mistaking partial AI progress for corruption.
    for cards in (prepared.fallback, prepared.ai):
        if cards is not None and (
            not isinstance(cards, list) or len(cards) > POOL_SIZE
            or any(not isinstance(c, dict) or not isinstance(c.get("themeInterest"), str) for c in cards)
        ):
            return True
    return prepared.fallback is not None and len(prepared.fallback) != POOL_SIZE


def _refill(cursor, user_id):
    # Keep unused reviewed cards while preparing only the missing ones.
    cursor.execute("""
        UPDATE studio_candidate_pools SET pool_id=%s,job_status='queued',queued_at=UTC_TIMESTAMP(6)
        WHERE user_id=%s AND job_status IN ('ready','failed')
    """, (str(uuid4()), user_id))


def prepare_interest(cursor, user_id, interest):
    """Prepare the signup fallback and queue AI in the same transaction as interest."""
    if interest is None:
        cursor.execute("DELETE FROM studio_candidate_pools WHERE user_id=%s", (user_id,))
        return
    level = level_for_user(cursor, user_id)
    prepared = _read_preparation(cursor, user_id)
    if _needs_new_pool(prepared, interest, level):
        _queue(cursor, user_id, interest, level, prepared is not None)
    elif prepared.retry_due:
        _refill(cursor, user_id)


def _take_ai(cursor, user_id, prepared, history, count):
    cards, remaining = studio_rotation.take_fresh(prepared.ai, history, count)
    if prepared.ai:
        cursor.execute("UPDATE studio_candidate_pools SET ai_json=%s WHERE user_id=%s",
                       (_json(remaining) if remaining else None, user_id))
    if prepared.status == "ready" or prepared.retry_due:
        _refill(cursor, user_id)
    return cards


def take_candidates(cursor, user_id, interest, level, batch, *, use_prepared):
    """Consume AI only for cards being revealed. Unused AI stays in the learner's pool."""
    history = studio_rotation.recent_keys(cursor, user_id)
    local, ai = None, []
    if use_prepared:
        prepared = _read_preparation(cursor, user_id)
        if _needs_new_pool(prepared, interest, level):
            local = _queue(cursor, user_id, interest, level, prepared is not None)
        else:
            local = prepared.fallback
            ai = _take_ai(cursor, user_id, prepared, history, VISIBLE_COUNT)
        if local is not None:
            cursor.execute("UPDATE studio_candidate_pools SET fallback_json=NULL WHERE user_id=%s", (user_id,))
    local = local or _fallback(interest, level, batch)
    for card in ai:
        # Preserve the topic mix when only part of the AI batch is ready.
        index = next((i for i, item in enumerate(local) if item.get("themeInterest") == card["themeInterest"]), 0)
        local.pop(index)
    return studio_rotation.select_round(cursor, user_id, interest, level, batch, ai + local, history=history)


def take_reroll(cursor, user_id, state):
    """A newly reviewed card may replace a local reserve only on an explicit reroll."""
    reserve = state.reserves.pop(0)
    if reserve.get("generation", {}).get("reviewId"):
        return reserve  # A private AI reserve from a round started before this release.
    prepared = _read_preparation(cursor, user_id)
    if _needs_new_pool(prepared, state.interest, state.level):
        return reserve
    history = studio_rotation.recent_keys(cursor, user_id)
    ai = _take_ai(cursor, user_id, prepared, history, 1)
    if not ai:
        return reserve
    # A late AI result can share an operation with a still-hidden local reserve.
    chosen = studio_rotation.select_round(cursor, user_id, state.interest, state.level, state.id,
                                          ai + state.reserves, history=history)
    state.reserves = chosen[1:]
    return chosen[0]


@dataclass
class CandidateRound:
    id: str
    interest: str
    level: str
    visible: list[str]
    reserves: list[dict]
    discarded: list[str]


def read_round(cursor, user_id):
    cursor.execute("""
        SELECT round_id,interest,learner_level,visible_json,reserves_json,discarded_json
        FROM studio_candidate_rounds WHERE user_id=%s
    """, (user_id,))
    row = cursor.fetchone()
    return CandidateRound(*row[:3], *(json.loads(value) for value in row[3:])) if row else None


def write_round(cursor, user_id, state, *, existing):
    values = (state.id, state.interest, state.level, _json(state.visible), _json(state.reserves),
              _json(state.discarded))
    if existing:
        cursor.execute("""
            UPDATE studio_candidate_rounds
            SET round_id=%s, interest=%s, learner_level=%s, visible_json=%s, reserves_json=%s, discarded_json=%s
            WHERE user_id=%s
        """, (*values, user_id))
    else:
        cursor.execute("""
            INSERT INTO studio_candidate_rounds(user_id,round_id,interest,learner_level,
                                                visible_json,reserves_json,discarded_json)
            VALUES (%s,%s,%s,%s,%s,%s,%s)
        """, (user_id, *values))


@dataclass(frozen=True)
class PreparationJob:
    user_id: int
    pool_id: str
    interest: str
    level: str
    lease_token: str
    pending: list


def _claim():
    lease = str(uuid4())
    with transaction() as cursor:
        cursor.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")
        # The worker never takes a learner-row lock while holding a pool lock.
        cursor.execute("""
            SELECT user_id,pool_id,interest,learner_level,ai_json FROM studio_candidate_pools
            WHERE job_status='queued' OR (job_status='running' AND lease_until<=UTC_TIMESTAMP(6))
            ORDER BY queued_at,user_id LIMIT 1 FOR UPDATE SKIP LOCKED
        """)
        row = cursor.fetchone()
        if row is None:
            return None
        cursor.execute("""
            UPDATE studio_candidate_pools
            SET job_status='running',lease_token=%s,lease_until=TIMESTAMPADD(SECOND,%s,UTC_TIMESTAMP(6))
            WHERE user_id=%s
        """, (lease, studio_content.POOL_GENERATION_TIMEOUT_SECONDS + 60, row[0]))
    return PreparationJob(*row[:4], lease, json.loads(row[4]) if row[4] else [])


def _can_prefetch(job):
    """Do not spend another inference slot when a learner is waiting."""
    with transaction() as cursor:
        cursor.execute("""
            SELECT 1 FROM studio_candidate_pools
            WHERE user_id=%s AND pool_id=%s AND lease_token=%s AND lease_until>UTC_TIMESTAMP(6)
            AND NOT EXISTS (SELECT 1 FROM studio_candidate_pools WHERE job_status='queued')
        """, (job.user_id, job.pool_id, job.lease_token))
        return cursor.fetchone() is not None


def _append(job, card):
    """Save one reviewed card and tell the generator whether to keep this turn."""
    with transaction() as cursor:
        cursor.execute("""
            SELECT ai_json FROM studio_candidate_pools
            WHERE user_id=%s AND pool_id=%s AND lease_token=%s AND lease_until>UTC_TIMESTAMP(6)
            FOR UPDATE
        """, (job.user_id, job.pool_id, job.lease_token))
        row = cursor.fetchone()
        if row is None:
            return False
        pending = json.loads(row[0]) if row[0] else []
        if len(pending) >= POOL_SIZE:
            return False
        cursor.execute("UPDATE studio_candidate_pools SET ai_json=%s WHERE user_id=%s",
                       (_json([*pending, card]), job.user_id))
        # Yield to other learners between cards. _finish moves us to the back
        # of the queue if there are still empty slots.
        cursor.execute("SELECT 1 FROM studio_candidate_pools WHERE job_status='queued' LIMIT 1")
        return cursor.fetchone() is None


def _finish(job, snapshots, status):
    with transaction() as cursor:
        # Interest changes and new leases invalidate any result from an older job.
        cursor.execute("""
            UPDATE studio_candidate_pools
            SET ai_json=COALESCE(%s,ai_json),job_status=%s,lease_token=NULL,lease_until=NULL,
                queued_at=CASE WHEN %s='failed' THEN UTC_TIMESTAMP(6) ELSE queued_at END
            WHERE user_id=%s AND pool_id=%s AND lease_token=%s AND lease_until>UTC_TIMESTAMP(6)
        """, (_json(snapshots) if snapshots is not None else None, status, status,
              job.user_id, job.pool_id, job.lease_token))
        if cursor.rowcount and status == "ready":
            prepared = _read_preparation(cursor, job.user_id)
            if len(prepared.ai) < POOL_SIZE:
                _refill(cursor, job.user_id)


def _generation_context(job):
    with transaction() as cursor:
        recent = load_recent_misses(cursor, job.user_id, 8)
        excluded = set(studio_rotation.recent_keys(cursor, job.user_id))
    for card in job.pending:
        excluded.update(studio_rotation._card_keys(card))
    weak = list(dict.fromkeys(a.concept.term for a in recent if a.concept and not a.recovered))[:2]
    return weak, excluded


async def _prepare_next():
    job = await run_in_threadpool(_claim)
    if job is None:
        return False
    try:
        weak, excluded = await run_in_threadpool(_generation_context, job)

        async def save(card):
            return await run_in_threadpool(_append, job, card)

        async def can_prefetch():
            return await run_in_threadpool(_can_prefetch, job)

        needed = POOL_SIZE - len(job.pending)
        if needed:
            snapshots = await studio_content.generate_candidates(
                job.interest, job.level, weak, job.pool_id, count=needed, on_candidate=save, can_prefetch=can_prefetch,
                is_recent=lambda card: not studio_rotation._card_keys(card).isdisjoint(excluded),
            )
            if not snapshots:
                raise CourseworkError("Studio produced no usable candidates.")
        await run_in_threadpool(_finish, job, None, "ready")
    except asyncio.CancelledError:
        try:
            await run_in_threadpool(_finish, job, None, "queued")
        except DatabaseUnavailable:
            pass  # An expired lease remains recoverable after a database or process restart.
        raise
    except Exception as error:
        log.warning("Studio preparation failed pool=%s error=%s", job.pool_id, type(error).__name__)
        await run_in_threadpool(_finish, job, None, "failed")
    return True


async def worker():
    """Process at most one queued preparation at a time per web process."""
    try:
        configured_client()
    except CourseworkError:
        return
    while True:
        try:
            if await _prepare_next():
                continue
        except DatabaseUnavailable:
            pass  # Web readiness and the durable queue recover independently.
        await asyncio.sleep(3)
