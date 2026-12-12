"""Use actual Studio workers, validation, persistence and round endpoints."""
import asyncio
import json
from types import SimpleNamespace
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient

from backend.app import studio_bank, studio_candidate_pool as pool, studio_content
from backend.app.main import app
from backend.tests.test_studio_ai_supply import SIX, SORTED, backlog, queued
from backend.tests.test_studio_candidate_round import HEADERS, SESSION, ROUND, revealed_cards
from backend.tests.test_studio_content import provider
from backend.tests.test_studio_live_api import cursor, studio_db


OTHER = {"codekkang_session": "y" * 43}


def bank_size(db):
    return db.execute("SELECT COUNT(*) FROM studio_ai_bank").fetchone()[0]


def prepare_six(db, monkeypatch):
    provider(monkeypatch, SIX.copy())
    assert asyncio.run(pool._prepare_next())
    assert backlog(db)[1] == [q["title"] for q in SIX]


@pytest.mark.parametrize("studio_source", ["0", "1"])
def test_reviewed_hint_survives_private_pool_bank_and_reopen(queued, monkeypatch, studio_source):
    monkeypatch.setenv("CODEGANG_STUDIO_ENABLED", studio_source)
    hints = ["곡을 차례로 살펴보며 지금까지의 합계를 기록해 보세요."]
    provider(monkeypatch, [{**SIX[0], "hints": hints}, httpx.Response(401)])
    assert asyncio.run(pool._prepare_next())
    card = json.loads(queued.execute("SELECT snapshot_json FROM studio_ai_bank").fetchone()[0])
    assert card["hints"] == hints
    assert not studio_bank._eligible({**card, "hints": ["return sum(tracks)"]})
    assert not studio_bank._eligible({**card, "hints": [{"private": "data"}]})
    del card["hints"]
    assert studio_bank._eligible(card)  # previous schema
    for session in [SESSION, OTHER]:
        with TestClient(app, cookies=session, headers=HEADERS) as client:
            items = revealed_cards(client, {} if session == SESSION else {"interest": "음악"}, 0)
            project = next(p for p in items if p["title"] == SIX[0]["title"])
            assert all(s["hints"] == hints for s in project["steps"])
            client.post("/api/studio/" + project["id"] + "/start", json={}).raise_for_status()
            shelf = client.get("/api/studio").raise_for_status().json()["projects"]
            restored = next(p for p in shelf if p["id"] == project["id"])
            assert all(s["hints"] == hints for s in restored["steps"])


def test_bank_supplies_another_learner_once_even_after_recent_history_rotates(queued, monkeypatch):
    prepare_six(queued, monkeypatch)
    titles = {q["title"] for q in SIX}
    with TestClient(app, cookies=OTHER, headers=HEADERS) as client:
        first = revealed_cards(client, {"interest": "음악"}, 3)
        assert {c["title"] for c in first} == titles
        assert all("reviewId" not in str(c) for c in first)
        for _ in range(4):
            later = revealed_cards(client, {"interest": "음악"}, 3)
            assert titles.isdisjoint(c["title"] for c in later)
    with TestClient(app, cookies=SESSION, headers=HEADERS) as client:
        assert {c["title"] for c in revealed_cards(client, {}, 3)} == titles
        assert titles.isdisjoint(c["title"] for c in revealed_cards(client, {}, 3))
    assert queued.execute("SELECT COUNT(*) FROM studio_ai_seen").fetchone() == (12,)


def test_bank_available_on_first_saved_round_and_reroll_with_live_refill(queued, monkeypatch):
    with queued.connection:
        queued.execute("INSERT INTO user_project_interests VALUES(32,'음악')")
    with TestClient(app, cookies=OTHER, headers=HEADERS) as client:
        first = client.post(ROUND, json={}).raise_for_status().json()["round"]
        with queued.connection:
            queued.execute("UPDATE studio_candidate_pools SET queued_at='2000-01-01' WHERE user_id=31")
        # The first three random local cards can already include a list sum.
        # Sorting cannot collide with those initial operations.
        provider(monkeypatch, [SORTED])
        assert asyncio.run(pool._prepare_next())
        assert client.get(ROUND).json()["round"] == first
        path = "/api/studio/" + first["candidates"][0]["id"] + "/reroll"
        new = client.post(path, json={}).raise_for_status().json()["round"]
        assert new["candidates"][0]["title"] == SORTED["title"]
        assert client.post(path, json={}).json()["round"] == new
        assert queued.execute("SELECT COUNT(*) FROM studio_ai_seen").fetchone() == (1,)


def test_bank_filters_level_topic_and_private_history(queued, monkeypatch):
    prepare_six(queued, monkeypatch)
    assert bank_size(queued) == 6
    titles = {q["title"] for q in SIX}
    with TestClient(app, cookies=OTHER, headers=HEADERS) as client:
        assert titles.isdisjoint(c["title"] for c in revealed_cards(client, {"interest": "게임"}, 3))
        monkeypatch.setattr(pool, "level_for_user", lambda *_: "BEGINNER")
        assert titles.isdisjoint(c["title"] for c in revealed_cards(client, {"interest": "음악"}, 3))


@pytest.mark.parametrize("topic", ["내가 직접 쓴 관심사", "음악, 개인 메모", "음악"])
def test_never_share_free_text_or_personalized_generation(queued, monkeypatch, topic):
    with queued.connection:
        pool.prepare_interest(queued, 31, topic)
    if topic == "음악":
        miss = SimpleNamespace(concept=SimpleNamespace(term="반복문"), recovered=False)
        monkeypatch.setattr(pool, "load_recent_misses", lambda *_: [miss])
    prepare_six(queued, monkeypatch)
    assert bank_size(queued) == 0


def test_offline_recovery_preserves_six_and_retries_failed_jobs(queued, monkeypatch):
    prepare_six(queued, monkeypatch)
    with queued.connection:
        queued.execute("UPDATE studio_candidate_pools SET job_status='ready' WHERE user_id=31")
    job = pool._claim()
    assert job and len(job.pending) == 6
    pool._finish(job, None, "failed")
    assert pool._claim() is None
    with queued.connection:
        queued.execute("UPDATE studio_candidate_pools SET queued_at='2000-01-01'")
    retry = pool._claim()
    assert retry and retry.pending == job.pending and retry.lease_token != job.lease_token
    assert not pool._append(job, job.pending[0])


def test_private_buffer_holds_18_and_stops_without_a_session(queued):
    job = pool._claim()
    for i in range(18):
        pool._append(job, {"title": str(i), "themeInterest": "음악"})
    assert not pool._append(job, {"title": "overflow", "themeInterest": "음악"})
    pool._finish(job, None, "ready")
    assert backlog(queued) == ("ready", [str(i) for i in range(18)])
    assert pool._claim() is None


def test_incomplete_or_unreviewed_cards_cannot_enter_shared_bank(queued, monkeypatch):
    provider(monkeypatch, [SIX[0], httpx.Response(401)])
    assert asyncio.run(pool._prepare_next())
    assert bank_size(queued) == 1
    raw, = queued.execute("SELECT snapshot_json FROM studio_ai_bank").fetchone()
    card = json.loads(raw)
    assert card["generation"]["reviewId"] != card["generation"]["titleReviewId"]
    del card["generation"]["reviewId"]
    with queued.connection:
        queued.execute("UPDATE studio_ai_bank SET snapshot_json=%s", (json.dumps(card),))
    with TestClient(app, cookies=OTHER, headers=HEADERS) as client:
        assert SIX[0]["title"] not in [c["title"] for c in revealed_cards(client, {"interest": "음악"}, 3)]


def test_explicit_topic_cannot_replay_the_creators_private_copy(queued, monkeypatch):
    prepare_six(queued, monkeypatch)
    with queued.connection:
        queued.execute("UPDATE user_project_interests SET interest='게임' WHERE user_id=31")
    with TestClient(app, cookies=SESSION, headers=HEADERS) as client:
        first = revealed_cards(client, {"interest": "음악"}, 0)
        for _ in range(3):
            revealed_cards(client, {"interest": "사진"}, 3)
        with queued.connection:
            queued.execute("UPDATE user_project_interests SET interest='음악' WHERE user_id=31")
        assert {c["title"] for c in first}.isdisjoint(c["title"] for c in revealed_cards(client, {}, 3))


def test_offline_shared_jobs_use_only_public_labels_and_yield_to_private_work(studio_db, monkeypatch):
    with studio_db.connection:
        pool.prepare_interest(studio_db, 31, "음악, 개인 메모")
    assert studio_db.execute("SELECT topic FROM studio_ai_topics").fetchall() == [("음악",)]
    calls = provider(monkeypatch, SIX[:1])
    assert not asyncio.run(pool._prepare_bank())
    assert calls == []
    job = pool._claim()
    pool._finish(job, None, "failed")
    assert asyncio.run(pool._prepare_bank())
    assert bank_size(studio_db) == 1
    assert len(calls) == 1 and calls[0]["interest"] == "음악" and not calls[0]["recent_wrong_concepts"]
    assert "개인 메모" not in str(calls)
    assert not asyncio.run(pool._prepare_bank())  # durable cooldown
    assert backlog(studio_db) == ("failed", [])


def test_idle_target_has_enough_distinct_goals_and_stops_at_capacity(queued, monkeypatch):
    assert len(set(studio_content.POOL_GOALS)) >= studio_bank.IDLE_TARGET
    prepare_six(queued, monkeypatch)
    monkeypatch.setattr(studio_bank, "IDLE_TARGET", 6)
    job = pool._claim()
    pool._finish(job, None, "failed")
    assert studio_bank.claim_topic() is None


def test_no_unexpected_learner_fields_can_be_shared(queued, monkeypatch):
    prepare_six(queued, monkeypatch)
    raw, = queued.execute("SELECT snapshot_json FROM studio_ai_bank LIMIT 1").fetchone()
    card = json.loads(raw)
    card["generation"]["request_id"] = str(uuid4())
    with queued.connection:
        assert not studio_bank.offer(queued, "BEGINNER", {**card, "progress": ["private"]})
        card["steps"][0]["code"] = "private"
        assert not studio_bank.offer(queued, "BEGINNER", card)


@pytest.mark.parametrize("field,value", [("title", 42), ("steps", []), ("scenarios", [{}])])
def test_malformed_shared_entry_does_not_hide_valid_neighbors(queued, monkeypatch, field, value):
    prepare_six(queued, monkeypatch)
    raw, = queued.execute("SELECT snapshot_json FROM studio_ai_bank WHERE id=1").fetchone()
    card = json.loads(raw)
    with queued.connection:
        queued.execute("UPDATE studio_ai_bank SET snapshot_json=%s WHERE id=1", (json.dumps(card | {field: value}),))
    with TestClient(app, cookies=OTHER, headers=HEADERS) as client:
        cards = revealed_cards(client, {"interest": "음악"}, 3)
    assert {q["title"] for q in SIX[1:]} <= {c["title"] for c in cards}


def test_worker_recovers_from_unexpected_bank_error_and_remains_cancellable(monkeypatch):
    attempts = []

    async def no_pending():
        return False

    async def fail_then_cancel():
        attempts.append(True)
        if len(attempts) == 1:
            raise ValueError("unexpected upstream data")
        raise asyncio.CancelledError

    async def pause(seconds):
        assert seconds > 0

    monkeypatch.setattr(pool, "configured_client", lambda: object())
    monkeypatch.setattr(pool, "_prepare_next", no_pending)
    monkeypatch.setattr(pool, "_prepare_bank", fail_then_cancel)
    monkeypatch.setattr(asyncio, "sleep", pause)
    with pytest.raises(asyncio.CancelledError):
        asyncio.run(pool.worker())
    assert len(attempts) == 2
