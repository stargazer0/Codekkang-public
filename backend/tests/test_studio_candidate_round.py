from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from backend.app import studio_candidate_pool as pools
from backend.app.main import app
from backend.tests.test_studio_live_api import cursor, studio_db


HEADERS = {"X-Codekkang-Request": "1"}
SESSION = {"codekkang_session": "x" * 43}
ROUND = "/api/studio/round"


def project_ids(round_state):
    return [item["id"] for item in round_state["candidates"]]


@pytest.mark.parametrize("studio_source", ["0", "1"])
def test_round_reveals_three_and_swaps_one_card_per_unused_reserve(studio_db, monkeypatch, studio_source):
    monkeypatch.setenv("CODEGANG_STUDIO_ENABLED", studio_source)
    request = {"requestId": str(uuid4())}
    with TestClient(app, cookies=SESSION, headers=HEADERS) as client:
        assert client.get(ROUND).json() == {"interest": "음악", "projects": [], "round": None}
        response = client.post(ROUND, json=request)
        assert response.status_code == 200, response.text
        initial = response.json()["round"]
        original = project_ids(initial)
        assert len(set(original)) == 3 and initial["remainingRerolls"] == 3
        assert studio_db.execute("SELECT COUNT(*) FROM studio_projects").fetchone() == (3,)
        seen = set(original)
        current = original[:]
        for slot, previous in enumerate(original):
            endpoint = f"/api/studio/{previous}/reroll"
            response = client.post(endpoint, json={})
            assert response.status_code == 200, response.text
            state = response.json()["round"]
            new = project_ids(state)
            assert new[slot] not in seen
            current[slot] = new[slot]
            assert new == current
            assert state["remainingRerolls"] == 2 - slot
            seen.add(new[slot])
            assert client.post(endpoint, json={}).json()["round"] == state
            assert client.get(ROUND).json()["round"] == state
            assert client.post(ROUND, json=request).json()["round"] == state
        assert len(seen) == 6
        assert studio_db.execute("SELECT COUNT(*) FROM studio_projects").fetchone() == (6,)
        assert client.post(f"/api/studio/{current[0]}/reroll", json={}).status_code == 409


def test_round_writes_preserve_saved_projects_and_scope_reroll_to_owner(studio_db):
    with TestClient(app, cookies=SESSION, headers=HEADERS) as client:
        response = client.post(ROUND, json={})
        assert response.status_code == 200, response.text
        saved = project_ids(response.json()["round"])[0]
        assert client.post(f"/api/studio/{saved}/save", json={}).status_code == 200
        assert client.post(f"/api/studio/{saved}/reroll", json={}).status_code == 409
        next_round = client.post(ROUND, json={}).json()
        assert saved in {project["id"] for project in next_round["projects"]}
        new_candidate = project_ids(next_round["round"])[0]
    with TestClient(app, cookies={"codekkang_session": "y" * 43}, headers=HEADERS) as other:
        assert other.post(f"/api/studio/{new_candidate}/reroll", json={}).status_code == 404


def test_late_ai_cannot_overwrite_a_new_preference_or_an_active_round(studio_db):
    with studio_db.connection:
        pools.prepare_interest(studio_db, 31, "음악")
    job = pools._claim()
    assert job.interest == "음악"
    with TestClient(app, cookies=SESSION, headers=HEADERS) as client:
        round_response = client.post(ROUND, json={}).json()["round"]
        with studio_db.connection:
            studio_db.execute("UPDATE user_project_interests SET interest='야구' WHERE user_id=31")
            pools.prepare_interest(studio_db, 31, "야구")
        pools._finish(job, [{"title": "오래된 생성 결과"}] * 6, "ready")
        assert studio_db.execute("""
            SELECT interest,job_status,ai_json FROM studio_candidate_pools WHERE user_id=31
        """).fetchone() == ("야구", "queued", None)
        assert client.get(ROUND).json()["round"] == round_response
        assert all(project["interest"] == "야구"
                   for project in client.post(ROUND, json={}).json()["round"]["candidates"])


def test_discarded_and_closed_round_candidates_cannot_reappear_or_be_saved(studio_db):
    with TestClient(app, cookies=SESSION, headers=HEADERS) as client:
        first = client.post(ROUND, json={}).json()["round"]
        replaced, still_visible, saved = project_ids(first)
        assert client.post(f"/api/studio/{saved}/save", json={}).status_code == 200
        replaced_round = client.post(f"/api/studio/{replaced}/reroll", json={}).json()["round"]
        assert set(project_ids(replaced_round)) == {
            item["id"] for item in client.get("/api/studio").json()["projects"]
        }
        assert client.post(ROUND, json={}).status_code == 200
        for closed in (replaced, still_visible):
            assert client.post(f"/api/studio/{closed}/save", json={}).status_code == 409
            assert client.post(f"/api/studio/{closed}/start", json={}).status_code == 409
        assert client.post(f"/api/studio/{saved}/start", json={}).status_code == 200


@pytest.mark.parametrize("trigger", ["interest", "round"])
def test_failed_ai_preparation_retries_after_cooldown_without_changing_visible_round(studio_db, trigger):
    def save_same_interest():
        with studio_db.connection:
            pools.prepare_interest(studio_db, 31, "음악")

    def preparation():
        return studio_db.execute("""
            SELECT pool_id,job_status FROM studio_candidate_pools WHERE user_id=31
        """).fetchone()

    save_same_interest()
    failed = pools._claim()
    with studio_db.connection:
        studio_db.execute("UPDATE studio_candidate_pools SET queued_at='2000-01-01' WHERE user_id=31")
    pools._finish(failed, None, "failed")
    with TestClient(app, cookies=SESSION, headers=HEADERS) as client:
        client.post(ROUND, json={}).raise_for_status()
        save_same_interest()
        assert preparation() == (failed.pool_id, "failed")
        with studio_db.connection:
            studio_db.execute("UPDATE studio_candidate_pools SET queued_at='2000-01-01' WHERE user_id=31")
        if trigger == "interest":
            save_same_interest()
        else:
            client.post(ROUND, json={}).raise_for_status()
        active = client.get(ROUND).json()["round"]
        new_id, status = preparation()
        assert new_id != failed.pool_id and status == "queued"
        recovered = pools._claim()
        assert recovered.pool_id == new_id and recovered.lease_token != failed.lease_token
        snapshots = pools._fallback("음악", "INTERMEDIATE", "recovered-fixture")
        pools._finish(recovered, snapshots, "ready")
        assert preparation() == (new_id, "ready")
        assert client.get(ROUND).json()["round"] == active
