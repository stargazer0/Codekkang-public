import json

import pytest

from backend.tests.studio_v2_fixture import pinned_project

from backend.app import studio_content
from backend.app.database import DatabaseUnavailable
from backend.migrations import coursework_live, studio_live
from backend.migrations.coursework_import import ImportFailure
from backend.tests.coursework_database import cursor as sqlite_cursor
from backend.tests.test_coursework_live_migration import AuditCursor, QualifiedCursor
from backend.tests.test_coursework_store import STAMP, legacy_assignment


@pytest.fixture
def restored(sqlite_cursor):
    cur = sqlite_cursor.connection.cursor(QualifiedCursor)
    cur.connection.create_function("UTC_TIMESTAMP", 0, lambda: "2026-01-05 04:05:06")
    cur.executescript("""
        CREATE TABLE main.users(id INTEGER PRIMARY KEY);
        INSERT INTO main.users VALUES (7),(8);
        ALTER TABLE codegang.project_concepts ADD COLUMN is_weak_target DEFAULT 0;
        CREATE TABLE studio_design_projects(studio_id PRIMARY KEY,project_id UNIQUE);
        CREATE TABLE level_check_attempts(user_id,passed,total,submitted_at STAMP);
        INSERT INTO level_check_attempts VALUES (7,3,3,'2026-01-01 00:00:00'),(8,3,3,'2026-01-07 00:00:00');
        CREATE TABLE studio_projects(id PRIMARY KEY,user_id,interest,status,snapshot_json,progress_json,
                                     final_output_json,request_id,position_no,created_at STAMP);
    """)
    legacy_assignment(cur)
    coursework_live.backfill(cur)
    core = {"title": "공연 시간", "story": "재생 시간을 합합니다.", "intent": "곡 길이를 더하세요.",
            "concept": "반복문", "starter": "def duration(values):\n    pass", "functionName": "duration",
            "cases": [{"args": [[3]], "output": 3}, {"args": [[]], "output": 0}]}
    projects = [pinned_project(kind, core, "음악", [], {}) for kind in ("goal", "compare")]
    for key, owner, status, project in (("one", 7, "active", projects[0]), ("two", 7, "saved", projects[1]),
                                        ("three", 8, "completed", projects[0]), ("four", 8, "candidate", projects[1])):
        attempts = [{"code": f"def s{i}():\n    return {i}\n", "passed": True, "feedback": "통과"}
                    for i in range(3 if status == "completed" else int(status == "active"))]
        final_output = json.dumps("도달") if status == "completed" else None
        cur.execute("""INSERT INTO main.studio_projects
                       VALUES(%s,%s,'음악',%s,%s,%s,%s,'batch',%s,%s)""",
                    (key, owner, status, json.dumps(project), json.dumps(attempts), final_output,
                     1 if key in ("one", "three") else 2, STAMP))
    studio_live.backfill(cur)
    return cur


def test_all_shelf_states_and_prior_coursework_coexist_after_repeat_migration(restored):
    cur = restored
    first = studio_live.verify(cur)
    assert first["source_projection_sha256"] == first["target_sha256"]
    assert [first[field] for field in ("candidate", "saved", "active", "completed")] == [1, 1, 1, 1]
    assert [first[field] for field in ("steps", "passed_steps", "users")] == [12, 4, 2]
    studio_live.backfill(cur)
    assert studio_live.verify(cur) == first
    cur.execute("SELECT COUNT(*) FROM codegang.problem_attempts")
    assert cur.fetchone() == (4,)
    coursework = coursework_live.verify(cur.connection.cursor(AuditCursor))
    assert coursework["issued_assignments"] == 1 and coursework["users"] == 1
    assert coursework["source_projection_sha256"] == coursework["target_sha256"]


@pytest.mark.parametrize("mutation", [
    "UPDATE main.studio_projects SET position_no=7 WHERE id='one'",
    "UPDATE main.studio_projects SET status='candidate' WHERE id='two'",
    "UPDATE codegang.user_projects SET current_step=1 WHERE current_step=2",
    "UPDATE codegang.problem_attempts SET feedback='다른 피드백'",
    "UPDATE codegang.problem_attempts SET user_id=99",
    "UPDATE codegang.problem_attempts SET test_result='{}'",
    "UPDATE codegang.projects SET level='ADVANCED' WHERE project_id IN (SELECT project_id FROM studio_design_projects)",
    "UPDATE codegang.problems SET question='다른 과제' WHERE project_id IN (SELECT project_id FROM studio_design_projects)",
    "DELETE FROM studio_design_projects WHERE studio_id='three'",
])
def test_audit_catches_shelf_assignment_progress_and_grading_drift(restored, mutation):
    restored.execute(mutation)
    with pytest.raises((ImportFailure, DatabaseUnavailable)):
        studio_live.verify(restored)
