"""Exercise the preparation worker and the same round endpoints used by the web UI."""

import asyncio
import json

import httpx
import pytest
from fastapi.testclient import TestClient

from backend.app import studio_candidate_pool as pools, studio_content as studio
from backend.app.main import app
from backend.tests.test_studio_candidate_round import HEADERS, ROUND, SESSION
from backend.tests.test_studio_content import provider
from backend.tests.test_studio_generation import TOTAL, LONGEST, exercise
from backend.tests.test_studio_live_api import cursor, studio_db


SHORTEST = exercise("shortest", "    return min(tracks)", "가장 짧은 곡", [1, 2, 2])
TRACKS = exercise("count", "    return len(tracks)", "트랙 개수", [2, 1, 2])
RANGE = exercise("spread", "    return max(tracks) - min(tracks)", "곡 길이 차이", [2, 0, 2])
SORTED = exercise("order", "    return sorted(tracks)", "곡 순서 정하기", [[1, 3], [2], [2, 4]])
SIX = [TOTAL, LONGEST, SHORTEST, TRACKS, RANGE, SORTED]


@pytest.fixture
def queued(studio_db, monkeypatch):
    monkeypatch.setattr(pools, "load_recent_misses", lambda *_: [])
    with studio_db.connection:
        pools.prepare_interest(studio_db, 31, "음악")
    return studio_db


def backlog(db):
    status, raw = db.execute("SELECT job_status,ai_json FROM studio_candidate_pools WHERE user_id=31").fetchone()
    return status, [card["title"] for card in json.loads(raw or "[]")]


def new_round(client):
    return client.post(ROUND, json={}).raise_for_status().json()["round"]


def test_worker_keeps_reviewed_card_on_later_upstream_failure(queued, monkeypatch):
    calls = provider(monkeypatch, [LONGEST, httpx.Response(401)])
    assert asyncio.run(pools._prepare_next())
    assert backlog(queued)[1] == ["가장 긴 트랙"]
    assert len(calls) == 2
    with TestClient(app, cookies=SESSION, headers=HEADERS) as client:
        state = new_round(client)
        assert len(state["candidates"]) == 3 and state["remainingRerolls"] == 3
        assert state["candidates"][0]["title"] == "가장 긴 트랙"
        assert "return max" not in json.dumps(state)
        assert backlog(queued)[1] == []


def test_offline_worker_rotates_goals_without_syntax_guide_and_skips_exhausted_slot(queued, monkeypatch):
    invalid = {**TOTAL, "solution": "def duration(tracks):\n    return str(tracks)"}
    calls = provider(monkeypatch, [invalid] * studio.MAX_CANDIDATE_ATTEMPTS + SIX[1:])
    assert asyncio.run(pools._prepare_next())
    assert backlog(queued)[1] == [item["title"] for item in SIX[1:]]
    assert all(body["interest"] == "음악" and 0 < len(body["repair_feedback"]) <= 700 for body in calls)
    assert "목표" in calls[0]["repair_feedback"] and "append" not in calls[0]["repair_feedback"]
    assert calls[0]["repair_feedback"] != calls[-1]["repair_feedback"]


@pytest.mark.parametrize("studio_source", ["0", "1"])
def test_unused_ai_survives_new_round_and_refill_avoids_repeats(queued, monkeypatch, studio_source):
    monkeypatch.setenv("CODEGANG_STUDIO_ENABLED", studio_source)
    provider(monkeypatch, SIX.copy())
    assert asyncio.run(pools._prepare_next())
    with TestClient(app, cookies=SESSION, headers=HEADERS) as client:
        first = new_round(client)
        assert [c["title"] for c in first["candidates"]] == [item["title"] for item in SIX[:3]]
        assert backlog(queued) == ("queued", [item["title"] for item in SIX[3:]])
        # Both a published and a pending duplicate must be repaired before caching.
        extra = exercise("first", "    return tracks[0] * 2", "첫 곡 두 번 재생", [2, 4, 8])
        provider(monkeypatch, [TOTAL, TRACKS, extra, httpx.Response(401)])
        assert asyncio.run(pools._prepare_next())
        assert backlog(queued)[1] == [item["title"] for item in SIX[3:]] + [extra["title"]]
        second = new_round(client)
        assert [c["title"] for c in second["candidates"]] == [item["title"] for item in SIX[3:]]
        assert backlog(queued)[1] == [extra["title"]]
        path = f'/api/studio/{second["candidates"][1]["id"]}/reroll'
        rerolled = client.post(path, json={}).raise_for_status().json()["round"]
        assert rerolled["candidates"][1]["title"] == extra["title"]
        assert rerolled["remainingRerolls"] == 2
        assert client.post(path, json={}).json()["round"] == rerolled
        assert backlog(queued)[1] == []


def test_running_worker_serves_reroll_without_replaying_consumed_cards(queued, monkeypatch):
    with TestClient(app, cookies=SESSION, headers=HEADERS) as client:
        first = new_round(client)
        provider(monkeypatch, [RANGE, SORTED, httpx.Response(401)])
        upstream = studio.configured_client()
        started, resume = asyncio.Event(), asyncio.Event()

        class Delayed:
            async def request(self, step, body, **kwargs):
                # Draft 2 can now start before card 1 is published. Its reviews
                # still wait for that commit, so pause them during the reroll.
                if step == "grade" and "def order(" in body["submission"]:
                    started.set()
                    await resume.wait()
                return await upstream.request(step, body, **kwargs)

        monkeypatch.setattr(studio, "configured_client", Delayed)

        async def run():
            task = asyncio.create_task(pools._prepare_next())
            try:
                await asyncio.wait_for(started.wait(), timeout=3)
                assert backlog(queued) == ("running", [RANGE["title"]])
                assert client.get(ROUND).json()["round"] == first
                path = f'/api/studio/{first["candidates"][0]["id"]}/reroll'
                next_state = client.post(path, json={}).raise_for_status().json()["round"]
                assert next_state["candidates"][0]["title"] == RANGE["title"]
                assert next_state["candidates"][1:] == first["candidates"][1:]
                assert backlog(queued) == ("running", [])
            finally:
                resume.set()
                await task

        asyncio.run(run())
        assert backlog(queued)[1] == [SORTED["title"]]


def test_stale_worker_cannot_add_card_to_replaced_pool(queued):
    job = pools._claim()
    with queued.connection:
        pools.prepare_interest(queued, 31, "게임")
    assert not pools._append(job, {"title": "old"})
    assert backlog(queued) == ("queued", [])


def test_busy_queue_serves_another_learner_before_filling_reserves(queued, monkeypatch):
    with queued.connection:
        pools.prepare_interest(queued, 32, "게임")
        queued.execute("UPDATE studio_candidate_pools SET queued_at='2001-01-01' WHERE user_id=31")
        queued.execute("UPDATE studio_candidate_pools SET queued_at='2002-01-01' WHERE user_id=32")
    calls = provider(monkeypatch, [LONGEST, SHORTEST, httpx.Response(401)])
    assert asyncio.run(pools._prepare_next())
    assert backlog(queued) == ("queued", [LONGEST["title"]])
    assert asyncio.run(pools._prepare_next())
    assert [call["interest"] for call in calls] == ["음악", "게임"]
    raw, = queued.execute("SELECT ai_json FROM studio_candidate_pools WHERE user_id=32").fetchone()
    assert [item["title"] for item in json.loads(raw)] == [SHORTEST["title"]]


def test_cancelled_refill_preserves_reviewed_card_and_retries_only_missing_work(queued, monkeypatch):
    job = pools._claim()
    card, _ = studio._build_candidate(TOTAL, ["반복문"], "음악", [], {}, [])
    assert pools._append(job, card)
    pools._finish(job, None, "queued")
    calls = provider(monkeypatch, SIX[1:])
    assert asyncio.run(pools._prepare_next())
    assert len(calls) == 5
    assert backlog(queued) == ("queued", [item["title"] for item in SIX])


def test_ai_checks_still_reject_wrong_expected_value_and_failed_review(queued, monkeypatch):
    from backend.tests.ai_stub import studio_review_result

    def review(request):
        result = studio_review_result(request)
        if "longest(" in request["submission"]:
            result.update(score=0, verdict="오류")
            for item in result["items"]:
                item.update(earned=0, reason="반환값이 제목과 다릅니다.")
        return result

    wrong = {**TOTAL, "tests": [*TOTAL["tests"], "assert duration([4]) == 18"]}
    # SORTED was drafted against a rejected predecessor. Never publish it or
    # use it to satisfy the repair request for the original slot.
    calls = provider(monkeypatch, [wrong, LONGEST, SORTED, RANGE, httpx.Response(401)], review)
    assert asyncio.run(pools._prepare_next())
    assert "반환값이 제목과 다릅니다." in calls[3]["repair_feedback"]
    assert backlog(queued)[1] == [RANGE["title"]]
