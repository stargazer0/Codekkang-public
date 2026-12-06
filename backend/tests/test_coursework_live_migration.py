from datetime import datetime
from hashlib import sha256
import json

import pytest

from backend.tests.coursework_database import Cursor, cursor as sqlite_cursor
from backend.tests.test_coursework_store import GRADE, STAMP, legacy_assignment, legacy_attempt

def migration():
    from backend.migrations import coursework_live
    return coursework_live


def latest_grade():
    code = "def f(): return 4"
    when = datetime(2026, 1, 5, 3, 4, 5, 555555)
    return {"assignment_id": "test", "code_hash": sha256(code.encode()).digest(), "code": code,
            "created_at": when, "completed_at": when, "grading_token": None,
            "grade_json": json.dumps({"score": 20, "verdict": "오류", "feedback": "검토",
                                      "run_result": {"passed": 0, "total": 1,
                                                     "failures": [{"test": "assert f()==0", "error": "mismatch"}]}})}


def test_live_migration_verifies_full_raw_grade_and_normalized_results():
    source = latest_grade()
    expected = migration().expected_attempt(source, {"grading_detail": None})
    assert expected["grading_detail"] == json.loads(source["grade_json"])
    assert expected["test_result"] == {"passed": 0, "total": 1, "failed": ["assert f()==0"], "error": None}
    assert expected["graded_at"] == datetime(2026, 1, 5, 3, 4, 5)


def test_live_retryable_job_retains_pregrade_local_runner_evidence():
    source = dict(latest_grade(), grade_json=None, completed_at=None)
    evidence = {"passed": 1, "total": 1, "failures": []}
    expected = migration().expected_attempt(source, {"grading_detail": json.dumps({"run_result": evidence})})
    assert expected["test_result"] == {"passed": 1, "total": 1, "failed": [], "error": None}
    assert expected["grading_detail"] == {"run_result": evidence}
    assert expected["status"] == "FAILED" and expected["graded_at"] is None


def test_nonfinal_attempt_cannot_smuggle_in_grade_or_feedback():
    source = dict(latest_grade(), grade_json=None, completed_at=None, grading_token="leased")
    with pytest.raises(migration().ImportFailure):
        migration().expected_attempt(source, {"grading_detail": '{"score":100,"feedback":"private"}'})


def test_mapping_validation_rejects_non_unique_target_id():
    expected = [("PRIMARY", "assignment_id,code_hash", 0), ("attempt_id", "attempt_id", 1)]
    with pytest.raises(migration().ImportFailure):
        migration().check_unique_indexes("cw_design_submissions", expected)


def test_mapping_validation_accepts_automatically_named_foreign_key_indexes():
    indexes = [("PRIMARY", "assignment_id,code_hash", 0), ("unique_attempt", "attempt_id", 0),
               ("foreign_key_helper", "assignment_id", 1)]
    migration().check_unique_indexes("cw_design_submissions", indexes)


def test_mapping_validation_rejects_wrong_answer_hash_width():
    columns = [("assignment_id", "char(36)", "ascii_bin", "NO"), ("code_hash", "binary(16)", None, "NO"),
               ("attempt_id", "bigint(20) unsigned", None, "NO")]
    with pytest.raises(migration().ImportFailure):
        migration().check_columns("cw_design_submissions", columns)


class QualifiedCursor(Cursor):
    def execute(self, sql, params=()):
        return super().execute(sql.replace("codekkang.", "main."), params)


class AuditCursor(QualifiedCursor):
    def row(self, values):
        return dict(zip((field[0] for field in self.description), values)) if values is not None else None

    def fetchone(self):
        return self.row(super().fetchone())

    def fetchall(self):
        return [self.row(row) for row in super().fetchall()]


@pytest.fixture
def restored(sqlite_cursor):
    cur = sqlite_cursor.connection.cursor(QualifiedCursor)
    cur.executescript("""
        CREATE TABLE main.users(id INTEGER PRIMARY KEY);
        INSERT INTO main.users VALUES (7),(8);
        ALTER TABLE codegang.project_concepts ADD COLUMN is_weak_target DEFAULT 0;
    """)
    legacy_assignment(cur)
    legacy_attempt(cur)
    cur.execute("UPDATE coursework_submissions SET grade_json=%s,completed_at=%s,grading_token=NULL,lease_until=NULL",
                (json.dumps(GRADE), STAMP))
    cur.execute("INSERT INTO coursework_assignments(id,user_id,created_at) VALUES ('pending',8,%s)", (STAMP,))
    migration().backfill(cur)
    return cur, cur.connection.cursor(AuditCursor)


def test_live_backfill_repeat_preserves_keys_and_catches_new_ungraded_answer(restored):
    cur, audit = restored
    original = migration().verify(audit)
    assert (original["users"], original["issued_assignments"], original["unissued_reservations"],
            original["submissions"], original["graded"]) == (2, 1, 1, 1, 1)
    assert original["source_projection_sha256"] == original["target_sha256"]
    migration().backfill(cur)
    assert migration().verify(audit) == original
    legacy_attempt(cur, "def f(xs): return 2")
    migration().backfill(cur)
    updated = migration().verify(audit)
    assert (updated["submissions"], updated["graded"], updated["stored_test_results"]) == (2, 1, 1)
    assert updated["source_projection_sha256"] == updated["target_sha256"]


@pytest.mark.parametrize("change", [
    "UPDATE codegang.problem_attempts SET score=5",
    "UPDATE codegang.problem_attempts SET user_id=999",
    """UPDATE codegang.problems SET rubric='[{"item":"개수","points":100.0}]'""",
    "DELETE FROM main.cw_design_submissions",
    "INSERT INTO codegang.problem_attempts(problem_id,user_id) SELECT problem_id,user_id FROM codegang.problem_attempts",
    "UPDATE main.coursework_assignments SET latest_code_hash=X'00' WHERE id='p'",
])
def test_audit_rejects_grade_owner_mapping_duplicate_and_pointer_drift(restored, change):
    cur, audit = restored
    cur.execute(change)
    with pytest.raises(migration().ImportFailure):
        migration().verify(audit)
