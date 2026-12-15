"""Administration with actual SQL queries against a disposable adapted SQLite cursor."""

from contextlib import contextmanager
from datetime import date, datetime, timedelta
import json
import sqlite3
from uuid import uuid4

from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest

from backend.app import admin_content, study
from backend.app.api import admin, auth, practice
from backend.app.concept_catalog import DictionaryEntry
from backend.app.passwords import hash_password, verify_password
from backend.tests.coursework_database import Cursor, cursor


class AdminCursor(Cursor):
    def execute(self, sql, params=()):
        sql = sql.replace("UTC_TIMESTAMP() + INTERVAL 9 HOUR", "datetime(CURRENT_TIMESTAMP, '+9 hours')")
        sql = sql.replace("UTC_TIMESTAMP()", "CURRENT_TIMESTAMP")
        sql = sql.replace("TIMESTAMPADD(SECOND, %s, CURRENT_TIMESTAMP)", "datetime(CURRENT_TIMESTAMP, ? || ' seconds')")
        sql = sql.replace("ON DUPLICATE KEY UPDATE document=VALUES(document)",
                          "ON CONFLICT(kind,item_id) DO UPDATE SET document=excluded.document")
        return super().execute(sql.replace("ON DUPLICATE KEY UPDATE document=NULL",
                                           "ON CONFLICT(kind,item_id) DO UPDATE SET document=NULL"), params)


@pytest.fixture
def panel(cursor, monkeypatch):
    db = cursor.connection
    cur = db.cursor(AdminCursor)
    monkeypatch.setitem(sqlite3.converters, "DAY", lambda stamp: date.fromisoformat(stamp.decode()))
    monkeypatch.setitem(sqlite3.adapters, (date, sqlite3.PrepareProtocol), date.isoformat)
    cur.executescript("""
        CREATE TABLE users (id INTEGER PRIMARY KEY, username UNIQUE, password_hash, nickname UNIQUE, role,
            created_at STAMP DEFAULT CURRENT_TIMESTAMP, status DEFAULT 'active', suspension_until DAY,
            suspension_reason, suspended_by, suspended_at STAMP);
        INSERT INTO users(id,username,role) VALUES (1,'admin','user'),(2,'operator','admin');
        CREATE TABLE assignments(user_id,project_slug,version);
        CREATE TABLE placement_results(user_id,level);
        CREATE TABLE steps(project_slug,version,step_id);
        CREATE TABLE step_progress(user_id,project_slug,version,step_id,score);
        CREATE TABLE practice_projects(user_id,steps_json);
        INSERT INTO placement_results VALUES (1,'basic');
        INSERT INTO steps VALUES ('a',1,1),('b',1,1),('b',1,2);
        INSERT INTO step_progress VALUES (1,'a',1,1,100),(1,'b',1,1,100);
        CREATE TABLE sessions(token_hash,user_id,expires_at);
        CREATE TABLE admin_audit_log(id INTEGER PRIMARY KEY,actor_id,actor,target_user_id,target,action,detail,
                                     created_at STAMP DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE study_profiles(user_id,skill_level,exp,streak,last_streak_date DAY,streak_freezes);
        CREATE TABLE study_days(user_id);
        CREATE TABLE study_events(id INTEGER PRIMARY KEY,user_id,study_date DAY,kind,menu,correct,ref,title,concept,data,
                                  created_at STAMP DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE user_vocabulary(user_id,status,concept_id);
        CREATE TABLE word_cards(user_id,status,word_id);
        CREATE TABLE studio_projects(id,user_id,status,interest,snapshot_json,progress_json,created_at STAMP DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE studio_hidden(studio_id,reason,hidden_by,hidden_at STAMP DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE admin_content(kind,item_id,document,edited_at DEFAULT CURRENT_TIMESTAMP,PRIMARY KEY(kind,item_id));
    """)
    for key in (1, 2):
        cur.execute("INSERT INTO sessions VALUES (%s,%s,'2100-01-01')", (auth.require_token(str(key)*43), key))

    db.commit()

    @contextmanager
    def tx():
        with db:
            yield cur

    monkeypatch.setattr(admin, "transaction", tx)
    monkeypatch.setattr(auth, "transaction", tx)
    monkeypatch.setattr(practice, "transaction", tx)
    app = FastAPI()
    app.include_router(auth.router)
    app.include_router(admin.router)
    app.include_router(practice.router)
    with TestClient(app, headers={"X-Codekkang-Request": "1", "Content-Type": "application/json"},
                    cookies={auth.SESSION_COOKIE: "2"*43}) as client:
        yield client, cur


def test_all_admin_reads_and_writes_require_db_role_even_for_admin_username(panel):
    client, cur = panel
    client.cookies.set(auth.SESSION_COOKIE, "1"*43)
    for method, path, body in [
        ("GET", "users", None), ("GET", "users/2", None), ("GET", "stats", None), ("GET", "audit-logs", None),
        ("POST", "users/1/admin", {"is_admin": True}), ("DELETE", "users/2", None),
        ("POST", "users/2/reset-password", {}), ("POST", "users/2/suspend", {"days": None, "reason": "사유"}),
        ("POST", "users/2/unsuspend", {}), ("GET", "studio-projects", None),
        ("GET", f"studio-projects/{uuid4()}", None), ("POST", f"studio-projects/{uuid4()}/hide", {"hidden": False}),
        ("GET", "content/quiz", None), ("DELETE", "content/concepts/id", None),
        ("POST", "content/concepts", {"term": "이름", "meaning": "뜻"}),
        ("PUT", "content/concepts/id", {"term": "이름", "meaning": "뜻"}),
    ]:
        response = client.request(method, "/api/admin/" + path, json=body)
        assert response.status_code == 403 and response.json()["detail"] == "관리자만 할 수 있어요."
    assert cur.execute("SELECT COUNT(*) FROM admin_audit_log").fetchone() == (0,)


def test_moderation_invalidates_sessions_and_preserves_password_privacy(panel):
    client, cur = panel
    target = "/api/admin/users/1"
    body = {"reason": "테스트", "days": 1}
    assert client.post("/api/admin/users/2/suspend", json=body).status_code == 400
    assert client.delete("/api/admin/users/2").status_code == 400
    assert client.post("/api/admin/users/2/admin", json={"is_admin": False}).status_code == 400
    assert client.post(target + "/suspend", json=body | {"days": 2}).status_code == 422
    assert client.post(target + "/suspend", json=body | {"reason": "  "}).status_code == 422
    assert client.post(target + "/suspend", json=body).status_code == 200
    assert cur.execute("SELECT user_id FROM sessions").fetchall() == [(2,)]
    assert client.get(target).json()["suspension"]["by"] == "operator"
    assert client.get("/api/admin/stats").json()["summary"]["suspended"] == 1
    password = client.post(target + "/reset-password", json={}).json()["temp_password"]
    assert verify_password(password, cur.execute("SELECT password_hash FROM users WHERE id=1").fetchone()[0])
    assert password not in client.get("/api/admin/audit-logs").text
    credentials = {"username": "admin", "password": password}
    assert client.post("/api/auth/login", json=credentials | {"password": "bad"}).status_code == 401
    assert client.post("/api/auth/login", json=credentials).status_code == 403
    assert client.post(target + "/unsuspend", json={}).status_code == 200
    assert client.post(target + "/admin", json={"is_admin": True}).status_code == 200
    assert client.get(target).json()["is_admin"]
    assert client.delete(target).status_code == 200
    assert client.get(target).status_code == 404
    assert client.post("/api/auth/login", json=credentials).status_code == 401
    logs = client.get("/api/admin/audit-logs").json()
    assert [entry["action"] for entry in logs] == ["delete", "grant_admin", "unsuspend", "reset_password", "suspend"]


def test_expired_suspension_and_password_rotation(panel):
    client, cur = panel
    today = datetime.now(auth.KST).date()
    old = "OriginalTest!123"
    cur.execute("UPDATE users SET status='suspended', suspension_until=%s, password_hash=%s WHERE id=1",
                (today, hash_password(old)))
    assert client.get("/api/admin/users/1").json()["status"] == "active"
    assert auth.suspended("suspended", today + timedelta(days=1), today)
    assert auth.suspended("suspended", None, today)
    client.cookies.set(auth.SESSION_COOKIE, "1"*43)
    assert client.get("/api/auth/me").status_code == 200
    cur.execute("INSERT INTO sessions VALUES ('older-session',1,'2100-01-01')")
    payload = {"current_password": old, "new_password": "newPassword999"}
    assert client.post("/api/user/password", json=payload | {"current_password": "bad"}).status_code == 400
    assert client.post("/api/user/password", json=payload).status_code == 200
    assert cur.execute("SELECT token_hash FROM sessions WHERE user_id=1").fetchall() == [(auth.require_token("1"*43),)]
    assert client.post("/api/auth/login", json={"username": "admin", "password": old}).status_code == 401


def test_reports_use_only_observed_activity_and_do_not_expose_private_code(panel):
    client, cur = panel
    today = datetime.now(auth.KST).date()
    for correct in (1, 0):
        cur.execute("""INSERT INTO study_events(user_id,study_date,kind,menu,correct,ref,title,concept)
                       VALUES (1,%s,'daily','daily',%s,'d1','오늘 문제','변수')""", (today, correct))
    stats = client.get("/api/admin/stats").json()
    assert stats["summary"]["active_today"] == 1 and stats["summary"]["avg_accuracy"] == 25
    assert stats["top_wrong_concepts"][0]["users"] == 1
    assert stats["top_wrong_problems"][0]["wrong_rate"] == 50
    assert stats["daily_active"][-1]["active"] == 1
    detail = client.get("/api/admin/users/1").json()
    assert detail["weak_concepts"] == ["변수"]
    assert detail["stats"]["projects_completed"] == 1 and detail["skill"] == "중"
    key = str(uuid4())
    path = f"/api/admin/studio-projects/{key}"
    snap = {"title": "문제", "summary": "설명", "steps": [{"title": "첫 단계", "cases": "private"}]}
    cur.execute("""INSERT INTO studio_projects(id,user_id,status,interest,snapshot_json,progress_json)
                   VALUES (%s,1,'active','음악',%s,%s)""", (key, json.dumps(snap), '[{"code":"private","passed":false}]'))
    assert "steps" not in client.get("/api/admin/studio-projects").json()[0]
    assert "private" not in client.get(path).text
    assert client.post(path + "/hide", json={"hidden": True}).status_code == 422
    assert client.post(path + "/hide", json={"hidden": True, "reason": "오류"}).status_code == 200
    assert client.get(path).json()["hidden"]["by"] == "operator"
    assert client.post(path + "/hide", json={"hidden": False}).json()["hidden"] is None


def test_content_validation_publication_and_retirement(panel):
    client, _ = panel
    path = "/api/admin/content/rubrics"
    body = {"level": "중급", "target": "함수", "criteria": [{"item": "실행", "points": 100}]}
    assert client.post(path, json=body | {"criteria": [{"item": "오류", "points": 10}]}).status_code == 422
    assert client.post(path, json={"term": "개념", "meaning": "뜻"}).status_code == 422
    quiz = {"question": "어떤 것?", "options": ["1", "2"], "answer": 2}
    assert client.post("/api/admin/content/quiz", json=quiz).status_code == 422
    assert client.post("/api/admin/content/quiz", json=quiz | {"answer": True}).status_code == 422
    key = client.post(path, json=body).json()["id"]
    assert len(client.get(path).json()) == 4
    assert client.put(path + "/" + key, json=body | {"target": "정렬"}).json()["target"] == "정렬"
    assert client.delete(path + "/r2").status_code == 200
    assert client.delete(path + "/r2").status_code == 404
    assert {r["id"] for r in client.get(path).json()} == {"r1", "r3", key}
    assert len(client.get("/api/admin/audit-logs").json()) == 3


def test_quiz_answer_key_edit_invalidates_lesson_and_daily_revisions(panel, monkeypatch):
    client, cur = panel
    lesson = "algo_max"
    key = "managed-legacy-question"
    quiz = {"question": "어느 값인가요?", "concept": practice.LESSONS[lesson]["title"],
            "options": ["첫째", "둘째"], "answer": 0}
    # Exercise overlays already stored before any revision metadata existed.
    cur.execute("INSERT INTO admin_content(kind,item_id,document) VALUES ('quiz',%s,%s)",
                (key, json.dumps({**quiz, "id": key})))
    monkeypatch.setattr(admin_content, "dictionary_entries", lambda _: [
        DictionaryEntry(str(i), f"개념 {i}", "python", "", f"뜻 {i}") for i in range(4)
    ])
    groups = practice.lesson_questions(cur)
    refs = [q["ref"] for group in groups.values() for q in group]
    day = date.fromordinal(50 * len(refs) + refs.index(key))
    monkeypatch.setattr(study, "today", lambda: day)
    accepted = []
    monkeypatch.setattr(study, "record", lambda *args, **fields: accepted.append(fields) or {})

    lesson_path = f"/api/lessons/{lesson}"
    quiz_path = "/api/admin/content/quiz"
    lesson_item = next(q for q in client.get(lesson_path).json()["quiz"] if q["ref"] == key)
    daily = client.get("/api/daily").json()
    daily_item = daily["items"][1]
    assert lesson_item["ref"] == daily_item["ref"] == key
    for item in (lesson_item, daily_item):
        assert "answer" not in item and "_revision" not in item
    assert lesson_item["revision"] == daily_item["revision"]

    updated = client.put(f"{quiz_path}/{key}", json={**quiz, "answer": 1}).raise_for_status().json()
    assert updated == {**quiz, "answer": 1, "id": key}
    assert next(q for q in client.get(quiz_path).json() if q["id"] == key) == updated
    attempt = {"ref": key, "choice": 0, "revision": lesson_item["revision"]}
    daily_attempt = {"idx": 1, "date": daily["date"], "choice": 0, "revision": daily_item["revision"]}
    assert client.post("/api/quiz/check", json=attempt).status_code == 409
    assert client.post("/api/daily/answer", json=daily_attempt).status_code == 409
    assert accepted == []

    fresh_lesson = next(q for q in client.get(lesson_path).json()["quiz"] if q["ref"] == key)
    fresh_daily = client.get("/api/daily").json()["items"][1]
    assert fresh_lesson["revision"] == fresh_daily["revision"] != lesson_item["revision"]
    assert "_revision" not in fresh_lesson and "_revision" not in fresh_daily
    result = client.post("/api/quiz/check", json={**attempt, "choice": 1, "revision": fresh_lesson["revision"]})
    assert result.raise_for_status().json()["correct"]
    result = client.post("/api/daily/answer", json={**daily_attempt, "choice": 1, "revision": fresh_daily["revision"]})
    assert result.raise_for_status().json()["correct"]
    assert [attempt["kind"] for attempt in accepted] == ["quiz", "daily"]
