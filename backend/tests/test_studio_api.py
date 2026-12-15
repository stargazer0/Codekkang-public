import json
import sqlite3
from uuid import uuid4

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from backend.app.api import studio
from backend.app.integrations.coursework_cpython import RunnerUnavailable


api = FastAPI()
api.include_router(studio.router)
HEADERS = {"X-Codekkang-Request": "1", "Content-Type": "application/json"}
KEY = str(uuid4())
CODE = "def transform(data):\n    return data"


@pytest.mark.parametrize(("method", "path", "body"), [
    ("GET", "/api/studio", None),
    ("POST", "/api/studio/generate", {}),
    ("POST", f"/api/studio/{KEY}/save", {}),
    ("DELETE", f"/api/studio/{KEY}", {}),
    ("POST", f"/api/studio/{KEY}/start", {}),
    ("POST", f"/api/studio/{KEY}/steps/1/submit", {"code": CODE}),
])
def test_all_studio_operations_require_a_session(method, path, body):
    with TestClient(api) as client:
        response = client.request(method, path, json=body, headers=HEADERS)
    assert response.status_code == 401


def test_cross_origin_generation_is_rejected_before_requesting_ai():
    with TestClient(api) as client:
        response = client.post("/api/studio/generate", json={},
                               headers=HEADERS | {"Origin": "https://elsewhere.test"})
    assert response.status_code == 403


@pytest.fixture
def stored(monkeypatch):
    public = {"title": "음악 차트", "summary": "내 차트를 완성합니다.", "reason": "음악을 좋아해요.",
              "preview": {"input": ["별", "별"], "output": 2},
              "steps": [{"title": f"단계 {n}", "instructions": "변환 함수를 작성하세요.",
                         "starterCode": "def transform(data):\n    pass",
                         "hints": ["항목을 세어 보세요."], "examples": [{"input": [["별"]], "output": 1}]} for n in (1, 2)]}
    monkeypatch.setattr(studio.studio_content, "public_project", lambda snapshot: public)
    return studio.StoredProject(KEY, "음악", "candidate", {"model_answer": "private"}, [], None)


def test_retry_same_answer_once_after_legacy_syntax_failure(stored, monkeypatch):
    stored.status = "active"
    stored.progress = [{"code": CODE, "passed": False, "feedback": studio.studio_content.LEGACY_EXECUTION_ERROR}]
    monkeypatch.setenv("COURSEWORK_RUNNER_ENABLED", "0")
    assert stored.already_checked(1, CODE)
    monkeypatch.setenv("COURSEWORK_RUNNER_ENABLED", "1")
    assert not stored.already_checked(1, CODE)
    stored.record(1, CODE, {"passed": False, "feedback": "실행 중 RuntimeError 오류가 발생했습니다."})
    assert stored.already_checked(1, CODE)


def test_saved_project_keeps_complete_preview_and_hides_solution(stored):
    stored.status = "saved"
    result = stored.public()
    assert result.status == "saved" and result.completedSteps == 0
    assert result.previewInput == '["별", "별"]' and result.previewOutput == "2"
    assert result.steps[0].examples[0].input == "transform(['별'])"
    assert result.steps[0].examples[0].output == "1"
    assert all(s.code is None and not s.passed for s in result.steps)
    assert "private" not in result.model_dump_json()


def test_only_the_current_step_accepts_code_and_passed_replays_are_idempotent(stored):
    def conflict(step, code=CODE):
        with pytest.raises(HTTPException) as exc:
            stored.already_checked(step, code)
        assert exc.value.status_code == 409

    conflict(1)
    stored.status = "saved"
    conflict(1)
    stored.status = "active"
    conflict(2)
    assert not stored.already_checked(1, CODE)
    stored.record(1, CODE, {"passed": False, "feedback": "다시 확인하세요.", "output": None})
    assert stored.public().steps[0].code == CODE and stored.public().completedSteps == 0
    assert stored.already_checked(1, CODE)
    corrected = CODE + " + []"
    assert not stored.already_checked(1, corrected)
    stored.record(1, corrected, {"passed": True, "feedback": "통과", "output": None})
    assert stored.already_checked(1, corrected)
    conflict(1)
    assert not stored.already_checked(2, CODE)
    stored.record(2, CODE, {"passed": True, "feedback": "완성", "output": [1, 2]})
    final = stored.public()
    assert final.status == "completed" and final.finalOutput == "[1, 2]" and final.completedSteps == 2
    assert stored.already_checked(2, CODE)
    conflict(2, corrected)


def test_new_generation_keeps_saved_ideas_and_lookups_are_owner_scoped(stored):
    db = sqlite3.connect(":memory:")
    try:
        class Cursor(sqlite3.Cursor):
            def execute(self, sql, params=()):
                return super().execute(sql.replace("%s", "?"), params)

        cursor = db.cursor(factory=Cursor)
        cursor.execute("CREATE TABLE studio_hidden (studio_id TEXT PRIMARY KEY)")
        cursor.execute("CREATE TABLE studio_shelf_removed (studio_id TEXT PRIMARY KEY)")
        cursor.execute("CREATE TABLE user_project_interests (user_id INTEGER, interest TEXT)")
        cursor.execute("INSERT INTO user_project_interests VALUES (1,'음악')")
        cursor.execute("""CREATE TABLE studio_projects (
            id TEXT, user_id INTEGER, interest TEXT, status TEXT, snapshot_json TEXT, progress_json TEXT,
            final_output_json TEXT, request_id TEXT, created_at INTEGER, position_no INTEGER)""")
        saved, forgotten, latest, private = [str(uuid4()) for _ in range(4)]
        for key, owner, status, batch, timestamp in [
            (saved, 1, "saved", "old", 1), (forgotten, 1, "candidate", "old", 1),
            (latest, 1, "candidate", "new", 2), (private, 2, "active", "other", 3),
        ]:
            cursor.execute("INSERT INTO studio_projects VALUES (?,?,'음악',?,?,'[]',NULL,?,?,1)",
                           (key, owner, status, json.dumps(stored.snapshot), batch, timestamp))
        shelf = studio._library(cursor, 1)
        assert shelf.interest == "음악"
        assert {str(p.id) for p in shelf.projects} == {saved, latest}
        with pytest.raises(HTTPException) as exc:
            studio._read(cursor, 1, private)
        assert exc.value.status_code == 404
    finally:
        db.close()


@pytest.mark.parametrize(("error", "status"), [
    (ValueError("unexpected generator validation failure"), 500),
    (RunnerUnavailable(), 503),
])
def test_a_failed_generator_releases_its_reservation_for_an_immediate_retry(monkeypatch, error, status):
    pending = set()

    def reserve(digest, body, batch, lease):
        if pending:
            raise HTTPException(409)
        pending.add(lease)
        return None, (1, "음악", "BEGINNER", [])

    def finish(user_id, lease, batch, interest, snapshots, level=None):
        pending.remove(lease)
        return studio.StudioLibrary(interest=interest, projects=[])

    responses = [error, []]

    async def generate(*args):
        result = responses.pop(0)
        if isinstance(result, Exception):
            raise result
        return result

    monkeypatch.setattr(studio, "_reserve_generation", reserve)
    monkeypatch.setattr(studio, "_finish_generation", finish)
    monkeypatch.setattr(studio.studio_content, "generate_candidates", generate)
    with TestClient(api, raise_server_exceptions=False, cookies={"codekkang_session": "x" * 43}) as client:
        assert client.post("/api/studio/generate", json={}, headers=HEADERS).status_code == status
        assert client.post("/api/studio/generate", json={}, headers=HEADERS).status_code == 200
