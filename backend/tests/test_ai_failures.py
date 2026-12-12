"""Only bounded, non-content diagnostics may be persisted for failed attempts."""

import asyncio
from contextlib import nullcontext
from hashlib import sha256
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

import pytest

from backend.app import ai_failures
from backend.app.database import DatabaseUnavailable
from backend.migrations import provision_demo


@pytest.fixture
def cursor(monkeypatch):
    for key in ("DB_HOST", "DB_NAME", "DB_USER", "DB_PASSWORD"):
        monkeypatch.setenv(key, "configured")
    cursor = Mock()
    monkeypatch.setattr(ai_failures, "transaction", lambda: nullcontext(cursor))
    return cursor


def test_review_diagnostic_is_searchable_by_each_identifier(cursor):
    request, batch, review = [str(uuid4()) for _ in range(3)]
    asyncio.run(ai_failures.record(
        request, "studio_review", "generate: duplicate_project",
        batch_id=batch, slot=2, attempt=3, review_id=review,
        criteria="제목과 결과의 일치, 두 후보 풀이의 차이",
    ))
    sql, row = cursor.execute.call_args.args
    assert "INSERT INTO ai_failures" in sql
    assert row == (request, "studio_review", "generate: duplicate_project", batch, 2, 3,
                   review, "제목과 결과의 일치, 두 후보 풀이의 차이", None, None)


def test_queue_timeout_is_distinct_from_a_model_timeout(cursor):
    for code in ("grade: queue_timeout", "generate: queue_timeout", "grade: timeout"):
        asyncio.run(ai_failures.record(str(uuid4()), "studio_review", code))
        assert cursor.execute.call_args.args[1][2] == code


def test_record_uses_only_the_submission_digest(cursor):
    assignment = str(uuid4())
    digest = sha256(b"private learner submission").digest()
    asyncio.run(ai_failures.record(str(uuid4()), "coursework_grade", "grade: gpu_busy",
                                   assignment_id=assignment, code_hash=digest))
    _, row = cursor.execute.call_args.args
    assert row[2] == "grade: gpu_busy"
    assert row[-2:] == (assignment, digest)


def test_free_text_and_unknown_fields_never_enter_diagnostics(cursor):
    secret = "learner-name-secret"
    asyncio.run(ai_failures.record(
        str(uuid4()), "studio_generate", "generate: " + secret,
        batch_id=secret, slot=secret, attempt=-1, review_id=secret, assignment_id=secret,
        code_hash=secret.encode(), criteria="제목과 결과의 일치, " + secret,
    ))
    _, row = cursor.execute.call_args.args
    assert secret not in repr(row)
    assert row[2] == "unknown"
    assert row[3:] == (None, None, None, None, "제목과 결과의 일치", None, None)
    asyncio.run(ai_failures.record(secret, "studio_generate", "generate: invalid_json"))
    asyncio.run(ai_failures.record(str(uuid4()), secret, "grade: gpu_busy"))
    cursor.execute.assert_called_once()


def test_logging_is_optional_and_does_not_swallow_cancellation(monkeypatch, cursor):
    cursor.execute.side_effect = DatabaseUnavailable()
    asyncio.run(ai_failures.record(str(uuid4()), "coursework_generate", "rubric: timeout"))
    cursor.execute.side_effect = asyncio.CancelledError()
    with pytest.raises(asyncio.CancelledError):
        asyncio.run(ai_failures.record(str(uuid4()), "studio_review", "grade: timeout"))
    monkeypatch.delenv("DB_PASSWORD")
    asyncio.run(ai_failures.record(str(uuid4()), "studio_review", "grade: timeout"))
    assert cursor.execute.call_count == 2


def test_failure_schema_is_applied_before_version_is_recorded(monkeypatch):
    completed = SimpleNamespace(returncode=0, stdout=b"ccle_catalog_committed\n", stderr=b"")
    run = Mock(return_value=completed)
    monkeypatch.setattr(provision_demo.subprocess, "run", run)
    args = SimpleNamespace(manifest=provision_demo.DEFAULT_MANIFEST, check=False, sudo=False,
                           env_file=None, file=None, project_name=None)
    assert provision_demo.provision(args, "x" * 64) == 0
    script = run.call_args.kwargs["input"].decode()
    # A v15 installation must skip all earlier portal DDL and the one-time
    # study history import when adding diagnostics. A v16 rerun skips both.
    guard = "IF NOT EXISTS (SELECT 1 FROM schema_migrations WHERE version = {}) THEN"
    study_block = script.split(guard.format(15), 1)[1].split("END IF|", 1)[0]
    for table in ("study_events", "admin_content", "word_cards", "practice_projects"):
        assert f"CREATE TABLE IF NOT EXISTS {table}" in study_block
    assert "ai_failures" not in study_block
    failure_block = script.split(guard.format(16), 1)[1].split("END IF|", 1)[0]
    assert "CREATE TABLE IF NOT EXISTS ai_failures" in failure_block
    assert "study_events" not in failure_block
    backfill = script.split("INSERT INTO study_events(", 1)[1].split(";", 1)[0]
    assert "WHERE NOT EXISTS (SELECT 1 FROM schema_migrations WHERE version=15)" in backfill
    assert script.index("GRANT INSERT ON `__M1_DB__`.ai_failures") < script.index("(15), (16)")
