from datetime import datetime
import json

import pytest

from backend.tests.studio_v2_fixture import pinned_project

from backend.app import studio_content, studio_store
from backend.app.database import DatabaseUnavailable
from backend.tests.test_studio_content import EXERCISE


@pytest.fixture(params=["goal", "change"])
def stored(request):
    core = studio_content._analysis(EXERCISE, ["반복문"])
    snapshot = pinned_project(request.param, core, "음악", [], {"attempts": 1})
    # Additional frozen generator fields must survive a round trip too.
    snapshot["steps"][0]["generationVersion"] = 1
    stamp = datetime(2026, 12, 6, 12, 30, 20, 123456)
    meta = studio_store._metadata("studio-uuid", "request-uuid", 2, stamp, snapshot)
    assert meta["studio"]["createdAt"].endswith(".123456")
    header = ["studio-uuid", 42, "음악", snapshot["title"], snapshot["summary"], meta, None, None]
    rows = [
        [index, step["title"], step["instructions"], step["starterCode"], json.dumps(studio_store.step_assertions(step)),
         None, None, None, None]
        for index, step in enumerate(snapshot["steps"], 1)
    ]
    return snapshot, header, rows


def restore(header, rows):
    key, interest, status, snapshot, progress, output = studio_store._restore(
        [*header[:5], json.dumps(header[5]), *header[6:]], rows,
    )
    return status, json.loads(snapshot), json.loads(progress), json.loads(output) if output is not None else None


def test_candidates_and_bookmarks_roundtrip_without_enrollment(stored):
    snapshot, header, rows = stored
    assert restore(header, rows) == ("candidate", snapshot, [], None)
    header[5]["studio"]["saved"] = 1
    assert restore(header, rows) == ("saved", snapshot, [], None)


def test_resume_with_passed_and_failed_attempts_preserves_exact_text(stored):
    snapshot, header, rows = stored
    header[6:] = ["IN_PROGRESS", 2]
    rows[0][5:] = ["def stage1():\n    return 1\n", 100, "통과", None]
    rows[1][5:] = ["def stage2():\n    return '테스트'\n", 0, "다시 시도", None]
    assert restore(header, rows) == ("active", snapshot, [
        {"code": rows[0][5], "passed": True, "feedback": "통과"},
        {"code": rows[1][5], "passed": False, "feedback": "다시 시도"},
    ], None)
    header[7] = 3
    with pytest.raises(DatabaseUnavailable, match="enrollment disagrees"):
        restore(header, rows)


def test_final_output_retains_original_type_and_step(stored):
    snapshot, header, rows = stored
    header[6:] = ["COMPLETED", 3]
    for row in rows:
        row[5:] = ["code", 100, "통과", None]
    output = snapshot["scenarios"][0]["output"]
    rows[-1][-1] = json.dumps({"output": output})
    status, spec, progress, actual = restore(header, rows)
    assert (status, spec, actual) == ("completed", snapshot, output)
    assert len(progress) == 3 and all(p["passed"] for p in progress)
    rows[1][5:] = [None, None, None, None]
    with pytest.raises(DatabaseUnavailable, match="contiguous"):
        restore(header, rows)


def test_reapply_imports_new_steps_and_preserves_existing_success_and_feedback():
    passed = {"code": "first", "passed": True, "feedback": "ok"}
    failed = {"code": "try 1", "passed": False, "feedback": "retry"}
    fixed = {"code": "try 2", "passed": True, "feedback": "ok"}
    changes = studio_store._catchup_attempts("active", [passed, fixed], "active", [failed], 3)
    assert changes == [(1, passed), (2, fixed)]
    assert studio_store._catchup_attempts("active", [passed, fixed], "active", [passed, fixed], 3) == []
    with pytest.raises(DatabaseUnavailable, match="conflicts"):
        studio_store._catchup_attempts("active", [fixed], "active", [passed], 3)
    with pytest.raises(DatabaseUnavailable, match="conflicts"):
        studio_store._catchup_attempts("active", [dict(failed, feedback="different")], "active", [failed], 3)
    with pytest.raises(DatabaseUnavailable, match="regress"):
        studio_store._catchup_attempts("saved", [], "active", [], 3)
