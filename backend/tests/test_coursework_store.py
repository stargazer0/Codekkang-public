from datetime import datetime
from hashlib import sha256
import json

import pytest

from backend.app.database import DatabaseUnavailable
from backend.tests.coursework_database import cursor


STAMP = datetime(2026, 1, 2, 1, 2, 3, 456789)
SNAPSHOT = {
    "level": "중급", "form": "function", "concept_list": ["함수"],
    "problem": {"title": "수 세기", "concept": "함수", "story": "개수를 반환합니다",
                "intent": "개수 계산", "signature": "def f(xs):"},
    "starter_code": "def f(xs):\n    pass", "solution": "def f(xs):\n    return len(xs)",
    "tests": ["assert f([]) == 0"], "rubric": {"criteria": [{"item": "개수", "points": 100}]},
    "generation": {"blank_line": 2, "tests": ["discarded by runner"]},
}
CODE = "def f(xs):\r\n    return 1  # 한글 \r\n"
EVIDENCE = {"type": "tests", "passed": 0, "total": 1,
            "failures": [{"test": "assert f([]) == 0", "error": "AssertionError"}]}
GRADE = {"score": 70, "verdict": "오류", "feedback": "빈 목록을 확인하세요.", "run_result": EVIDENCE,
         "concepts_to_review": [{"concept": "함수"}], "metadata": {"request_id": "grade"}}


def test_writable_store_requires_explicit_enablement(monkeypatch):
    from backend.app import coursework_store as store

    monkeypatch.delenv("CODEGANG_COURSEWORK_ENABLED", raising=False)
    assert not store.enabled()
    monkeypatch.setenv("CODEGANG_COURSEWORK_ENABLED", "1")
    assert store.enabled()


def legacy_assignment(cur, snapshot=SNAPSHOT):
    cur.execute("INSERT INTO coursework_assignments (id,user_id,created_at,snapshot_json) VALUES ('p',7,%s,%s)",
                (STAMP, json.dumps(snapshot) if snapshot else None))


def legacy_attempt(cur, answer=CODE):
    digest = sha256(answer.encode("utf-8")).digest()
    cur.execute("""INSERT INTO coursework_submissions (assignment_id,code_hash,code,created_at,grading_token,lease_until)
                VALUES ('p',%s,%s,%s,'lease','2099-01-01')""", (digest, answer, STAMP))
    cur.execute("UPDATE coursework_assignments SET latest_code_hash=%s WHERE id='p'", (digest,))
    return digest


def test_issue_is_idempotent_and_reads_the_normalized_problem(cursor):
    from backend.app import coursework_store as store

    legacy_assignment(cursor, None)
    assert store.sync_assignment(cursor, 7, "p") is None
    assert store.read(cursor, 7) is None
    assert store.read(cursor, 7, published=False) == ("p", None, False, None, False, None)
    cursor.execute("UPDATE coursework_assignments SET snapshot_json=%s", (json.dumps(SNAPSHOT),))
    pair = store.sync_assignment(cursor, 7, "p")
    assert store.sync_assignment(cursor, 7, "p") == pair
    assert store.read(cursor, 7) == ("p", SNAPSHOT, False, None, False, None)
    assert store.read(cursor, 22, key="p") is None
    # Legacy copy is present for rollback, but cannot change normalized reads.
    cursor.execute("UPDATE coursework_assignments SET snapshot_json='{}'")
    cursor.execute("UPDATE codegang.problems SET question='정규화된 지문',blank_line=3")
    snapshot = store.read(cursor, 7)[1]
    assert snapshot["problem"]["story"] == "정규화된 지문"
    assert snapshot["generation"]["blank_line"] == 3
    cursor.execute("SELECT project_id FROM codegang.project_steps")
    assert cursor.fetchall() == [(pair[0],)]
    cursor.execute("SELECT concept_id FROM codegang.project_concepts")
    assert cursor.fetchall() == [(8,)]


def test_runner_evidence_survives_grade_failure_and_retry_reuses_the_exact_attempt(cursor):
    from backend.app import coursework_store as store

    legacy_assignment(cursor)
    store.sync_assignment(cursor, 7, "p")
    digest = legacy_attempt(cursor)
    attempt_id = store.sync_submission(cursor, 7, "p", digest)
    assert store.read(cursor, 7)[3:] == (CODE, True, None)
    store.save_evidence(cursor, 7, "p", digest, EVIDENCE)
    cursor.execute("UPDATE coursework_submissions SET grading_token=NULL,lease_until=NULL")
    assert store.sync_submission(cursor, 7, "p", digest) == attempt_id
    cursor.execute("SELECT status,test_result,grading_detail FROM codegang.problem_attempts")
    status, projected, detail = cursor.fetchone()
    assert status == "FAILED"
    assert json.loads(projected) == {"passed": 0, "total": 1, "failed": ["assert f([]) == 0"], "error": None}
    assert json.loads(detail)["run_result"] == EVIDENCE
    assert store.read(cursor, 7)[3:] == (CODE, False, None)
    cursor.execute("UPDATE coursework_submissions SET grading_token='retry',lease_until='2099-01-01'")
    assert store.sync_submission(cursor, 7, "p", digest) == attempt_id
    cursor.execute("UPDATE coursework_submissions SET grading_token=NULL,lease_until=NULL,grade_json=%s,completed_at=%s",
                   (json.dumps(GRADE), STAMP))
    assert store.sync_submission(cursor, 7, "p", digest) == attempt_id
    assert store.sync_submission(cursor, 7, "p", digest) == attempt_id
    assert store.read(cursor, 7)[3:] == (CODE, False, GRADE)
    cursor.execute("SELECT status,completed_at FROM codegang.user_projects")
    assert cursor.fetchone() == ("COMPLETED", STAMP.replace(microsecond=0))
    assert store.generation_history(cursor, 7) == (["함수"], ["함수"])
    alternative = CODE.replace("\r\n", "\n")
    second = legacy_attempt(cursor, alternative)
    assert store.sync_submission(cursor, 7, "p", second) != attempt_id
    assert store.read(cursor, 7, key="p", code_hash=digest)[3:] == (CODE, False, GRADE)
    assert store.read(cursor, 7)[3:] == (alternative, True, None)
    cursor.execute("SELECT COUNT(*),COUNT(DISTINCT answer_hash) FROM codegang.problem_attempts")
    assert cursor.fetchone() == (2, 1)
    with pytest.raises(DatabaseUnavailable):
        store.save_evidence(cursor, 8, "p", second, EVIDENCE)
    cursor.execute("UPDATE coursework_submissions SET code='changed' WHERE code_hash=%s", (second,))
    with pytest.raises(DatabaseUnavailable):
        store.sync_submission(cursor, 7, "p", second)
