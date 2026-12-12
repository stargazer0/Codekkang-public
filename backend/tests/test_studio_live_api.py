from contextlib import contextmanager
from datetime import datetime
import json
import sqlite3
from types import SimpleNamespace
from uuid import uuid4

from fastapi.testclient import TestClient
import pytest

from backend.app import studio_bank, studio_candidate_pool
from backend.app.api import studio
from backend.app.main import app
from backend.tests.coursework_database import Cursor, cursor
from backend.tests.test_studio_content import CORE, EXERCISE, LONGEST, provider


class StudioCursor(Cursor):
    def execute(self, sql, params=()):
        sql = sql.replace("INSERT IGNORE INTO", "INSERT OR IGNORE INTO")
        if sql == "SET TRANSACTION ISOLATION LEVEL REPEATABLE READ":
            sql = "SELECT 1"
        return super().execute(sql.replace("UTC_TIMESTAMP()", "CURRENT_TIMESTAMP").replace(" SKIP LOCKED", ""), params)


@pytest.fixture
def studio_db(cursor, monkeypatch):
    db = cursor.connection
    cur = db.cursor(StudioCursor)
    db.create_function("JSON_UNQUOTE", 1, lambda value: value)
    db.create_function("JSON_LENGTH", 1, lambda value: len(json.loads(value)) if value else None)
    # Match the microsecond precision used to order rapid successive publishes in MariaDB.
    db.create_function("published_at", 0, lambda: datetime.now().isoformat(" ", timespec="microseconds"))
    cur.executescript("""
        CREATE TABLE users (id INTEGER PRIMARY KEY);
        INSERT INTO users VALUES (31), (32);
        CREATE TABLE user_project_interests (user_id INTEGER PRIMARY KEY, interest TEXT);
        INSERT INTO user_project_interests VALUES (31,'음악');
        CREATE TABLE studio_generation_state (user_id INTEGER PRIMARY KEY,lease_token,lease_until);
        CREATE TABLE studio_hidden (studio_id TEXT PRIMARY KEY);
        CREATE TABLE studio_projects (id TEXT PRIMARY KEY,user_id,request_id,position_no,interest,
            status DEFAULT 'candidate',snapshot_json,progress_json,final_output_json,
            created_at STAMP DEFAULT (published_at()),UNIQUE(user_id,request_id,position_no));
        CREATE TABLE studio_candidate_pools (
            user_id INTEGER PRIMARY KEY,pool_id,interest,learner_level,fallback_json,ai_json,
            job_status TEXT DEFAULT 'queued',lease_token,lease_until,queued_at DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE studio_candidate_rounds (user_id INTEGER PRIMARY KEY,round_id,interest,learner_level,
            visible_json,reserves_json,discarded_json);
        CREATE TABLE studio_ai_bank (id INTEGER PRIMARY KEY,topic TEXT,learner_level TEXT,
            request_id TEXT UNIQUE,operation_key TEXT,snapshot_json TEXT,UNIQUE(topic,learner_level,operation_key));
        CREATE TABLE studio_ai_seen (user_id INTEGER,request_id TEXT,PRIMARY KEY(user_id,request_id));
        CREATE TABLE studio_ai_topics (topic TEXT,learner_level TEXT,next_attempt DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY(topic,learner_level));
        CREATE TABLE studio_design_projects (studio_id TEXT PRIMARY KEY,project_id INTEGER UNIQUE);
        ALTER TABLE codegang.user_projects ADD user_project_id INTEGER NOT NULL DEFAULT 1;
        ALTER TABLE codegang.projects ADD ready_at STAMP;
    """)

    @contextmanager
    def transaction():
        with db:
            yield cur

    owner = studio.require_token("x" * 43)
    monkeypatch.setenv("CODEGANG_STUDIO_ENABLED", "1")
    monkeypatch.setattr(studio, "transaction", transaction)
    monkeypatch.setattr(studio_candidate_pool, "transaction", transaction)
    monkeypatch.setattr(studio_bank, "transaction", transaction)
    monkeypatch.setattr(studio_candidate_pool, "level_for_user", lambda *_: "INTERMEDIATE")
    monkeypatch.setattr(studio, "current_learner", lambda cursor, digest, **kwargs:
                        SimpleNamespace(id=31 if digest == owner else 32))
    monkeypatch.setattr(studio, "read_result", lambda *_: {"qualified": True})
    monkeypatch.setattr(studio, "load_recent_misses", lambda *_: [])
    return cur


def test_studio_uses_normalized_candidates_attempts_and_resume_state(studio_db, monkeypatch):
    calls = provider(monkeypatch, [EXERCISE, LONGEST])
    headers = {"X-Codekkang-Request": "1"}
    request = {"requestId": str(uuid4())}
    with TestClient(app, cookies={"codekkang_session": "x" * 43}, headers=headers) as client:
        def post(path, payload):
            response = client.post(path, json=payload)
            assert response.status_code == 200, response.text
            assert response.headers["X-Studio-Source"] == "codegang-v1.2"
            return response.json()

        shelf = post("/api/studio/generate", request)
        assert post("/api/studio/generate", request) == shelf
        assert len(calls) == 2
        project = next(item for item in shelf["projects"] if "duration(" in item["steps"][0]["starterCode"])
        path = "/api/studio/" + project["id"]
        save = post(path + "/save", {})
        assert save["status"] == "saved"
        assert studio_db.execute("SELECT DISTINCT level FROM codegang.projects").fetchall() == [("INTERMEDIATE",)]
        studio_db.executescript("""
            CREATE TRIGGER codegang.reject_enrollment BEFORE INSERT ON user_projects
            BEGIN SELECT RAISE(ABORT, 'simulated enrollment failure'); END;
        """)
        with pytest.raises(sqlite3.IntegrityError, match="simulated enrollment failure"):
            client.post(path + "/start", json={})
        assert studio_db.execute("SELECT status FROM studio_projects WHERE id=%s",
                                 (project["id"],)).fetchone() == ("saved",)
        assert save in client.get("/api/studio").json()["projects"]
        studio_db.execute("DROP TRIGGER codegang.reject_enrollment")
        # Poison only the rollback copy. Reopening the shelf must use the v1.2 state and content.
        with studio_db.connection:
            studio_db.execute("UPDATE studio_projects SET status='completed',snapshot_json='{}' WHERE id=%s",
                              (project["id"],))
        response = client.get("/api/studio")
        assert response.headers["X-Studio-Source"] == "codegang-v1.2" and save in response.json()["projects"]
        assert post(path + "/start", {})["status"] == "active"
        code = CORE
        first = post(path + "/steps/1/submit", {"code": code})
        assert first["completedSteps"] == 1 and first["steps"][0]["passed"]
        assert first["steps"][1]["code"] == code
        assert post(path + "/steps/1/submit", {"code": code}) == first
        wrong = post(path + "/steps/2/submit", {"code": "def duration(values): return 0"})
        assert wrong["completedSteps"] == 1 and wrong["steps"][1]["feedback"] and not wrong["steps"][1]["passed"]
        with studio_db.connection:
            studio_db.execute("UPDATE studio_projects SET progress_json='[]' WHERE id=%s", (project["id"],))
        assert wrong in client.get("/api/studio").json()["projects"]
        assert studio_db.execute("SELECT current_step,status FROM codegang.user_projects").fetchone() == (
            2, "IN_PROGRESS")
        assert post(path + "/steps/2/submit", {"code": CORE})["completedSteps"] == 2
        final = post(path + "/steps/3/submit", {"code": CORE})
        assert final["status"] == "completed" and final["finalOutput"] == final["previewOutput"]
        assert final in client.get("/api/studio").json()["projects"]
    with TestClient(app, cookies={"codekkang_session": "y" * 43}, headers=headers) as other:
        assert other.get("/api/studio").json()["projects"] == []
        assert other.post(path + "/start", json={}).status_code == 404
