"""Private Studio candidate preparation and durable reroll state."""

import asyncio
from dataclasses import dataclass
import json
import logging
from uuid import uuid4

from starlette.concurrency import run_in_threadpool

from . import studio_content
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


def _read_preparation(cursor, user_id):
    cursor.execute("""
        SELECT interest,learner_level,fallback_json,ai_json,
               job_status='failed' AND queued_at<=TIMESTAMPADD(SECOND,%s,UTC_TIMESTAMP(6))
        FROM studio_candidate_pools WHERE user_id=%s FOR UPDATE
    """, (-FAILED_PREPARATION_COOLDOWN_SECONDS, user_id))
    row = cursor.fetchone()
    if row is None:
        return None
    interest, level, fallback, ai_candidates, expired = row
    return (interest, level, json.loads(fallback) if fallback is not None else None,
            json.loads(ai_candidates) if ai_candidates is not None else None, expired)


def _needs_new_pool(prepared, interest, level):
    if not prepared or prepared[:2] != (interest, level) or prepared[4]:
        return True
    # A prepared pull made before per-slot topics cannot be relabeled truthfully.
    return any(candidates is not None and (
        not isinstance(candidates, list) or len(candidates) != POOL_SIZE
        or any(not isinstance(candidate, dict) or not isinstance(candidate.get("themeInterest"), str)
               for candidate in candidates)
    ) for candidates in prepared[2:4])


def prepare_interest(cursor, user_id, interest):
    """Prepare the signup fallback and queue AI in the same transaction as interest."""
    if interest is None:
        cursor.execute("DELETE FROM studio_candidate_pools WHERE user_id=%s", (user_id,))
        return
    level = level_for_user(cursor, user_id)
    prepared = _read_preparation(cursor, user_id)
    if _needs_new_pool(prepared, interest, level):
        _queue(cursor, user_id, interest, level, prepared is not None)


def take_candidates(cursor, user_id, interest, level, batch, *, use_prepared):
    """Consume pending snapshots only into the new round held by the learner lock."""
    if not use_prepared:
        return _fallback(interest, level, batch)
    prepared = _read_preparation(cursor, user_id)
    if _needs_new_pool(prepared, interest, level):
        candidates = _queue(cursor, user_id, interest, level, prepared is not None)
    elif prepared[3] is not None:
        candidates = prepared[3]
        _queue(cursor, user_id, interest, level, existing=True)
        return candidates
    elif prepared[2] is not None:
        candidates = prepared[2]
    else:
        return _fallback(interest, level, batch)
    cursor.execute("UPDATE studio_candidate_pools SET fallback_json=NULL WHERE user_id=%s", (user_id,))
    return candidates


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


def _claim():
    lease = str(uuid4())
    with transaction() as cursor:
        cursor.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")
        # The worker never takes a learner-row lock while holding a pool lock.
        cursor.execute("""
            SELECT user_id,pool_id,interest,learner_level FROM studio_candidate_pools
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
    return PreparationJob(*row, lease)


def _finish(job, snapshots, status):
    with transaction() as cursor:
        # Interest changes and new leases invalidate any result from an older job.
        cursor.execute("""
            UPDATE studio_candidate_pools
            SET ai_json=%s,job_status=%s,lease_token=NULL,lease_until=NULL,
                queued_at=CASE WHEN %s='failed' THEN UTC_TIMESTAMP(6) ELSE queued_at END
            WHERE user_id=%s AND pool_id=%s AND lease_token=%s AND lease_until>UTC_TIMESTAMP(6)
        """, (_json(snapshots) if snapshots is not None else None, status, status,
              job.user_id, job.pool_id, job.lease_token))


def _weak_concepts(user_id):
    with transaction() as cursor:
        recent = load_recent_misses(cursor, user_id, 8)
    return list(dict.fromkeys(a.concept.term for a in recent if a.concept and not a.recovered))[:2]


async def _prepare_next():
    job = await run_in_threadpool(_claim)
    if job is None:
        return False
    try:
        weak = await run_in_threadpool(_weak_concepts, job.user_id)
        snapshots = await studio_content.generate_candidates(
            job.interest, job.level, weak, job.pool_id, count=POOL_SIZE,
        )
        if len(snapshots) != POOL_SIZE:
            raise CourseworkError("Studio did not produce a complete pool.")
        await run_in_threadpool(_finish, job, snapshots, "ready")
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
