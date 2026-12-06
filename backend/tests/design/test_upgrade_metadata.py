import hashlib
import json

import pytest


def test_old_problem_requires_matching_reviewed_metadata():
    from backend.migrations.design import upgrade_v12 as upgrade

    row = (37, "FILL_BLANK", "Fill the blank", "x = ____", "1", "assign one")
    identity = hashlib.sha256(json.dumps(row[1:], ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()
    with pytest.raises(upgrade.UpgradeError, match="37"):
        upgrade.backfill_values(row, {})
    supplied = {"source_sha256": identity, "blank_line": 1, "tests": ["assert x == 1"]}
    values = upgrade.backfill_values(row, {37: supplied})
    assert values[:3] == ("x = ____", None, 1)
    assert json.loads(values[3]) == ["assert x == 1"]
    with pytest.raises(upgrade.UpgradeError, match="37"):
        upgrade.backfill_values(row[:3] + ("x = ____ + 1",) + row[4:], {37: supplied})


@pytest.mark.parametrize("invalid", [{"tests": []}, {"tests": ["x = 1"]}, {"blank_line": 2}])
def test_incomplete_or_inapplicable_metadata_is_refused(invalid):
    from backend.migrations.design import upgrade_v12 as upgrade

    row = (3, "FILL_BLANK", "Fill", "x = ____", "1", None)
    supplied = {"source_sha256": upgrade.source_hash(row), "blank_line": 1, "tests": ["assert x == 1"]}
    with pytest.raises(upgrade.UpgradeError, match="3"):
        upgrade.backfill_values(row, {3: supplied | invalid})
