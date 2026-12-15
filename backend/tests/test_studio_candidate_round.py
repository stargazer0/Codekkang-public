import json
import sqlite3
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from backend.app import studio_candidate_pool as pools
from backend.app.api import studio
from backend.app.main import app
from backend.tests.test_studio_live_api import cursor, studio_db


HEADERS = {"X-Codekkang-Request": "1"}
SESSION = {"codekkang_session": "x" * 43}
ROUND = "/api/studio/round"


def project_ids(round_state):
    return [item["id"] for item in round_state["candidates"]]


def revealed_cards(client, request, rerolls):
    current = client.post(ROUND, json=request).raise_for_status().json()["round"]
    cards = current["candidates"][:]
    for _ in range(rerolls):
        endpoint = f"/api/studio/{project_ids(current)[0]}/reroll"
        current = client.post(endpoint, json={}).raise_for_status().json()["round"]
        cards.append(current["candidates"][0])
    return cards


@pytest.mark.parametrize("studio_source", ["0", "1"])
@pytest.mark.parametrize("rerolls", [0, 1, 2, 3])
def test_rotates_published_exercises_before_reuse(studio_db, monkeypatch, studio_source, rerolls):
    monkeypatch.setenv("CODEGANG_STUDIO_ENABLED", studio_source)
    seen = []
    with TestClient(app, cookies=SESSION, headers=HEADERS) as client:
        while len(seen) < 36:
            request = {"requestId": str(uuid4())}
            cards = revealed_cards(client, request, rerolls)
            signatures = [card["steps"][0]["starterCode"] for card in cards]
            assert len(set(signatures)) == len(signatures)
            assert set(signatures).isdisjoint(seen[-12:])
            seen.extend(signatures)
            assert client.post(ROUND, json=request).json() == client.get(ROUND).json()
    assert len(set(seen[:18])) == 18


def test_ready_pool_cannot_replay_last_round_under_new_ids_or_titles(studio_db):
    with studio_db.connection:
        pools.prepare_interest(studio_db, 31, "음악")
    job = pools._claim()
    raw, = studio_db.execute("SELECT fallback_json FROM studio_candidate_pools WHERE user_id=31").fetchone()
    cached = json.loads(raw)
    with TestClient(app, cookies=SESSION, headers=HEADERS) as client:
        original = revealed_cards(client, {}, 3)
        for card in cached:
            card["title"] += " (다시 생성)"
            card["generation"] = {"model": "test"}
            card["steps"][-1]["cases"].reverse()
        pools._finish(job, cached, "ready")
        next_cards = revealed_cards(client, {}, 3)
        assert {p["steps"][0]["starterCode"] for p in original}.isdisjoint(
            p["steps"][0]["starterCode"] for p in next_cards
        )
        assert pools._claim().pool_id != job.pool_id


def test_separate_learners_can_use_the_same_unseen_cards(studio_db):
    request = {"interest": "사진", "requestId": str(uuid4())}
    with TestClient(app, cookies=SESSION, headers=HEADERS) as client:
        first = revealed_cards(client, request, 3)
        second = revealed_cards(client, {"interest": "사진"}, 3)
    with TestClient(app, cookies={"codekkang_session": "y" * 43}, headers=HEADERS) as other:
        independent = revealed_cards(other, request, 3)
    assert [c["title"] for c in first] == [c["title"] for c in independent]
    assert {c["title"] for c in first}.isdisjoint(c["title"] for c in second)


@pytest.mark.parametrize("studio_source", ["0", "1"])
def test_round_reveals_three_and_swaps_one_card_per_unused_reserve(studio_db, monkeypatch, studio_source):
    monkeypatch.setenv("CODEGANG_STUDIO_ENABLED", studio_source)
    request = {"requestId": str(uuid4())}
    with TestClient(app, cookies=SESSION, headers=HEADERS) as client:
        assert client.get(ROUND).json() == {"interest": "음악", "projects": [], "round": None, "shelfLimit": 10}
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


@pytest.mark.parametrize("source", ["0", "1"])
def test_moderated_project_is_absent_and_all_mutations_are_blocked(studio_db, monkeypatch, source):
    monkeypatch.setenv("CODEGANG_STUDIO_ENABLED", source)
    with TestClient(app, cookies=SESSION, headers=HEADERS) as client:
        original = client.post(ROUND, json={}).json()["round"]
        hidden, saved, visible = project_ids(original)
        assert client.post(f"/api/studio/{saved}/save", json={}).status_code == 200
        with studio_db.connection:
            studio_db.execute("INSERT INTO studio_hidden VALUES (%s),(%s)", (hidden, saved))
        library = client.get(ROUND).json()
        assert library["projects"] == [] and project_ids(library["round"]) == [visible]
        assert [p["id"] for p in client.get("/api/studio").json()["projects"]] == [visible]
        for suffix, body in [("save", {}), ("start", {}), ("reroll", {}), ("steps/1/submit", {"code": "pass"})]:
            response = client.post(f"/api/studio/{hidden}/{suffix}", json=body)
            assert response.status_code == 403
        with studio_db.connection:
            studio_db.execute("DELETE FROM studio_hidden")
        restored = client.get(ROUND).json()
        assert project_ids(restored["round"]) == [hidden, saved, visible]
        assert restored["projects"][0]["id"] == saved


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
        # Six available cards are retained, with another chunk due offline.
        assert preparation()[1] == "queued"
        assert len(pools._claim().pending) == 6
        assert client.get(ROUND).json()["round"] == active


@pytest.mark.parametrize("column", ["fallback_json", "ai_json"])
def test_unthemed_prepared_pool_is_replaced_before_opening_round(studio_db, column):
    with studio_db.connection:
        pools.prepare_interest(studio_db, 31, "음악")
        previous, level, raw = studio_db.execute(
            "SELECT pool_id,learner_level,fallback_json FROM studio_candidate_pools WHERE user_id=31"
        ).fetchone()
        snapshots = json.loads(raw)
        for candidate in snapshots:
            candidate.pop("themeInterest", None)
            candidate["title"] = "테마가 없는 이전 캐시"
        stale, staged = json.dumps(snapshots), raw
        if column == "fallback_json":
            staged, stale = stale, None
        studio_db.execute(
            "UPDATE studio_candidate_pools SET fallback_json=%s,ai_json=%s WHERE user_id=31",
            (staged, stale),
        )
    with TestClient(app, cookies=SESSION, headers=HEADERS) as client:
        created = client.post(ROUND, json={"requestId": str(uuid4())}).raise_for_status().json()["round"]
        assert all(project["title"] != "테마가 없는 이전 캐시" for project in created["candidates"])
        assert {project["interest"] for project in created["candidates"]} == {"음악"}
        current = studio_db.execute(
            "SELECT pool_id,learner_level FROM studio_candidate_pools WHERE user_id=31"
        ).fetchone()
        assert current[0] != previous and current[1] == level


def test_round_exposes_each_frozen_card_topic_and_preserves_batch_interest(studio_db):
    interest = "음악, 게임, 야구"
    topics = ["음악", "게임", "야구"] * 2
    with studio_db.connection:
        studio_db.execute("UPDATE user_project_interests SET interest=%s WHERE user_id=31", (interest,))
        pools.prepare_interest(studio_db, 31, interest)
        raw, = studio_db.execute(
            "SELECT fallback_json FROM studio_candidate_pools WHERE user_id=31"
        ).fetchone()
        prepared = json.loads(raw)
        for project, topic in zip(prepared, topics):
            project["themeInterest"] = topic
        studio_db.execute(
            "UPDATE studio_candidate_pools SET fallback_json=%s WHERE user_id=31",
            (json.dumps(prepared),),
        )

    request = {"requestId": str(uuid4()), "interest": interest}
    with TestClient(app, cookies=SESSION, headers=HEADERS) as client:
        library = client.post(ROUND, json=request).raise_for_status().json()
        original = library["round"]["candidates"]
        assert library["interest"] == interest
        assert [project["interest"] for project in original] == topics[:3]
        response = client.post(f"/api/studio/{original[1]['id']}/reroll", json={})
        replaced = response.raise_for_status().json()["round"]
        assert [project["interest"] for project in replaced["candidates"]] == ["음악", "음악", "야구"]
        assert client.post(ROUND, json=request).raise_for_status().json()["round"] == replaced
        assert client.post(ROUND, json={**request, "interest": "다른 관심사"}).status_code == 409
    assert studio_db.execute("SELECT DISTINCT interest FROM studio_projects").fetchall() == [(interest,)]


@pytest.mark.parametrize("source", ["0", "1"])
def test_shelf_removal_is_owned_persistent_and_preserves_project_history(studio_db, monkeypatch, source):
    monkeypatch.setenv("CODEGANG_STUDIO_ENABLED", source)
    with TestClient(app, cookies=SESSION, headers=HEADERS) as client:
        saved, active, candidate = project_ids(client.post(ROUND, json={}).raise_for_status().json()["round"])
        assert client.post(f"/api/studio/{saved}/save", json={}).raise_for_status().json()["status"] == "saved"
        assert client.post(f"/api/studio/{active}/start", json={}).raise_for_status().json()["status"] == "active"
        assert client.request("DELETE", f"/api/studio/{candidate}", json={}).status_code == 404
        assert client.request("DELETE", f"/api/studio/{active}", json={},
                              headers={"Origin": "https://elsewhere.test"}).status_code == 403
    with TestClient(app, cookies={"codekkang_session": "y" * 43}, headers=HEADERS) as other:
        assert other.request("DELETE", f"/api/studio/{active}", json={}).status_code == 404
    with TestClient(app, cookies=SESSION, headers=HEADERS) as another_session:
        for key in (active, saved, active):
            response = another_session.request("DELETE", f"/api/studio/{key}", json={})
            assert response.status_code == 204 and response.content == b""
        for key in (active, saved):
            assert another_session.post(f"/api/studio/{key}/start", json={}).status_code == 404
            assert another_session.post(f"/api/studio/{key}/save", json={}).status_code == 404
        for read_source in ("0", source):
            monkeypatch.setenv("CODEGANG_STUDIO_ENABLED", read_source)
            library = another_session.get(ROUND).raise_for_status().json()
            assert library["projects"] == [] and project_ids(library["round"]) == [candidate]
            assert [p["id"] for p in another_session.get("/api/studio").json()["projects"]] == [candidate]
    assert studio_db.execute("SELECT status FROM studio_projects WHERE id=%s", (active,)).fetchone() == ("active",)
    assert studio_db.execute("SELECT status FROM studio_projects WHERE id=%s", (saved,)).fetchone() == ("saved",)


@pytest.mark.parametrize("source", ["0", "1"])
def test_shelf_capacity_requires_atomic_and_explicit_replacement(studio_db, monkeypatch, source):
    monkeypatch.setenv("CODEGANG_STUDIO_ENABLED", source)
    with TestClient(app, cookies=SESSION, headers=HEADERS) as client:
        def save(key, body=None):
            return client.post(f"/api/studio/{key}/save", json=body,
                               headers={"Content-Type": "application/json"})

        saved = []
        for _ in range(3):
            for key in project_ids(client.post(ROUND, json={}).raise_for_status().json()["round"]):
                save(key).raise_for_status()
                saved.append(key)
        last, pending, untouched = project_ids(client.post(ROUND, json={}).raise_for_status().json()["round"])
        save(last).raise_for_status()
        saved.append(last)
        assert client.get(ROUND).json()["shelfLimit"] == 10
        assert save(pending).status_code == 409

        with TestClient(app, cookies={"codekkang_session": "y" * 43}, headers=HEADERS) as other:
            round_data = other.post(ROUND, json={"interest": "영화"}).raise_for_status().json()["round"]
            other_id = project_ids(round_data)[0]
            other.post(f"/api/studio/{other_id}/save", json={}).raise_for_status()
        assert save(pending, {"replaceProjectIds": [other_id]}).status_code == 409
        assert save(pending, {"replaceProjectIds": [untouched]}).status_code == 409
        assert save(pending, {"replaceProjectIds": [saved[0], saved[0]]}).status_code == 409

        studio_db.executescript("""
            CREATE TRIGGER reject_studio_save BEFORE UPDATE ON studio_projects
            BEGIN SELECT RAISE(ABORT, 'simulated save failure'); END;
        """)
        with pytest.raises(sqlite3.IntegrityError, match="simulated save failure"):
            save(pending, {"replaceProjectIds": [saved[0]]})
        studio_db.execute("DROP TRIGGER reject_studio_save")
        assert {p["id"] for p in client.get(ROUND).json()["projects"]} == set(saved)

        body = {"replaceProjectIds": [saved[0]]}
        result = save(pending, body).raise_for_status().json()
        assert result == save(pending, body).raise_for_status().json()
        assert {p["id"] for p in client.get(ROUND).json()["projects"]} == set(saved[1:]) | {pending}
        assert studio_db.execute("SELECT studio_id FROM studio_shelf_removed").fetchall() == [(saved[0],)]


def test_existing_over_limit_shelf_preserves_all_projects_until_confirmed(studio_db, monkeypatch):
    monkeypatch.setattr(studio, "STUDIO_SHELF_LIMIT", 11)
    with TestClient(app, cookies=SESSION, headers=HEADERS) as client:
        saved = []
        for _ in range(3):
            for key in project_ids(client.post(ROUND, json={}).raise_for_status().json()["round"]):
                client.post(f"/api/studio/{key}/save", json={}).raise_for_status()
                saved.append(key)
        one, two, candidate = project_ids(client.post(ROUND, json={}).raise_for_status().json()["round"])
        for key in (one, two):
            client.post(f"/api/studio/{key}/save", json={}).raise_for_status()
            saved.append(key)
        monkeypatch.setattr(studio, "STUDIO_SHELF_LIMIT", 10)
        assert client.post(f"/api/studio/{candidate}/save",
                           json={"replaceProjectIds": saved[:1]}).status_code == 409
        assert {p["id"] for p in client.get(ROUND).json()["projects"]} == set(saved)
        assert client.post(f"/api/studio/{candidate}/save",
                           json={"replaceProjectIds": saved[:2]}).raise_for_status().json()["status"] == "saved"
        assert {p["id"] for p in client.get(ROUND).json()["projects"]} == set(saved[2:]) | {candidate}
