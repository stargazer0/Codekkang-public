from datetime import datetime
from hashlib import sha256

import pytest

from backend.migrations import coursework_import as importer


def test_import_uses_validated_tests_and_issued_starter_over_generated_candidates():
    snapshot = {
        "problem": {"title": "합", "story": "합을 구하세요", "intent": "반복", "signature": "def f(x):",
                    "concept": "반복문"},
        "starter_code": "def f(x):\n    pass", "solution": "def f(x): return sum(x)",
        "tests": ["assert f([]) == 0"], "rubric": {"criteria": [{"item": "합", "points": 100}]},
        "generation": {"tests": ["unverified candidate"], "blank_line": 2},
    }
    row = importer.function_problem(snapshot)
    assert row["function_signature"] == "def f(x):"
    assert row["code_template"] == "def f(x):\n    pass"
    assert row["model_answer"] == "def f(x): return sum(x)"
    assert row["tests"] == ["assert f([]) == 0"]
    assert row["blank_line"] == 2
    assert row["rubric"] == [{"item": "합", "points": 100}]
    del snapshot["generation"]
    assert importer.function_problem(snapshot)["blank_line"] is None


def attempt(grade, token=None):
    code = "def f(x):\r\n    return 0  \r\n"
    timestamp = datetime(2026, 12, 1, 12, 0, 0, 123456)
    return importer.attempt_fields(code, sha256(code.encode()).digest(), grade, timestamp,
                                   timestamp if grade else None, token)


def test_grade_preserves_the_original_errors_metadata_and_old_optional_fields():
    grade = {"verdict": "오류", "score": 25, "feedback": "일부 통과",
             "run_result": {"type": "tests", "passed": 1, "total": 2,
                            "failures": [{"test": "assert f(1) == 1", "error": "IndexError"}]},
             "metadata": {"request_id": "synthetic"}}
    row = attempt(grade)
    assert row["verdict"] == "WRONG"
    assert row["test_result"] == {"passed": 1, "total": 2, "failed": ["assert f(1) == 1"], "error": None}
    assert row["grading_detail"] == grade
    assert row["submitted_answer"] == "def f(x):\r\n    return 0  \r\n"
    assert row["answer_hash"] == sha256(b"def f(x):\n    return 0").hexdigest()
    del grade["run_result"]
    assert attempt(grade)["test_result"] is None


@pytest.mark.parametrize(("token", "status"), [(None, "FAILED"), ("synthetic-job", "GRADING")])
def test_retryable_and_inflight_attempts_have_no_grade(token, status):
    row = attempt(None, token)
    assert row["status"] == status
    assert all(row[k] is None for k in ("score", "verdict", "feedback", "graded_at", "test_result", "grading_detail"))


def test_raw_submission_hash_drift_aborts_without_disclosing_the_answer():
    with pytest.raises(importer.ImportFailure, match="hash") as failure:
        importer.attempt_fields("private-answer", bytes(32), None, datetime(2026, 12, 1), None, None)
    assert "private-answer" not in str(failure.value)
