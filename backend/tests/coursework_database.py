"""SQLite fixture for cross-schema coursework repository and HTTP contract tests."""

from datetime import datetime
import sqlite3

import pytest


class Cursor(sqlite3.Cursor):
    """Exercise relational queries with two attached, disposable databases."""

    def execute(self, sql, params=()):
        if sql == "SET TRANSACTION ISOLATION LEVEL READ COMMITTED":
            return super().execute("SELECT 1")
        sql = sql.replace("TIMESTAMPADD(SECOND,%s,UTC_TIMESTAMP(6))", "datetime(CURRENT_TIMESTAMP, ? || ' seconds')")
        sql = sql.replace("%s", "?").replace("UTC_TIMESTAMP(6)", "CURRENT_TIMESTAMP").replace("IF(", "IIF(")
        sql = sql.replace("BINARY name=BINARY ?", "name COLLATE BINARY=?")
        sql = sql.replace("FOR UPDATE", "")
        return super().execute(sql, params)


@pytest.fixture
def cursor(monkeypatch):
    monkeypatch.setitem(sqlite3.converters, "STAMP", lambda v: datetime.fromisoformat(v.decode()))
    monkeypatch.setitem(sqlite3.adapters, (datetime, sqlite3.PrepareProtocol), lambda v: v.isoformat(" "))
    db = sqlite3.connect(":memory:", detect_types=sqlite3.PARSE_DECLTYPES, check_same_thread=False)
    db.execute("ATTACH ':memory:' AS codegang")
    cur = db.cursor(Cursor)
    cur.executescript("""
        CREATE TABLE coursework_assignments (id PRIMARY KEY, user_id, created_at STAMP DEFAULT CURRENT_TIMESTAMP, latest_code_hash,
            snapshot_json, lease_until, generation_token);
        CREATE TABLE coursework_submissions (assignment_id, code_hash, code, grading_token, grade_json,
            created_at STAMP DEFAULT CURRENT_TIMESTAMP, completed_at STAMP, lease_until, PRIMARY KEY(assignment_id,code_hash));
        CREATE TABLE cw_design_users (legacy_user_id PRIMARY KEY, user_id UNIQUE);
        CREATE TABLE cw_design_assignments (assignment_id PRIMARY KEY, project_id UNIQUE, problem_id UNIQUE);
        CREATE TABLE cw_design_submissions (assignment_id, code_hash, attempt_id UNIQUE,
            PRIMARY KEY(assignment_id,code_hash));
        CREATE TABLE codegang.users (user_id INTEGER PRIMARY KEY, email UNIQUE, password_hash, nickname, role, status);
        CREATE TABLE codegang.concepts (concept_id INTEGER PRIMARY KEY, name);
        CREATE TABLE codegang.projects (project_id INTEGER PRIMARY KEY, source, created_for, title, topic, level,
            overview, full_code, prompt_input, status, created_at STAMP);
        CREATE TABLE codegang.project_steps (step_id INTEGER PRIMARY KEY, project_id, step_no, title, explanation, code);
        CREATE TABLE codegang.problems (problem_id INTEGER PRIMARY KEY, project_id, step_id, concept_id, problem_type,
            question, code_template, function_signature, blank_line, intent, model_answer, tests, rubric);
        CREATE TABLE codegang.project_concepts (project_id, concept_id);
        CREATE TABLE codegang.user_projects (user_id, project_id, status, started_at STAMP, current_step,
            completed_at STAMP, PRIMARY KEY(user_id,project_id));
        CREATE TABLE codegang.problem_attempts (attempt_id INTEGER PRIMARY KEY, user_id, problem_id, submitted_answer,
            answer_hash, status, score, verdict, feedback, test_result, grading_detail, submitted_at STAMP, graded_at STAMP);
        INSERT INTO codegang.concepts VALUES (8,'함수');
    """)
    try:
        yield cur
    finally:
        db.close()
