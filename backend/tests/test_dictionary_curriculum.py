"""Check that published dictionary cards fit the design schema and preserve the supplied cards."""

import json
from pathlib import Path


BACKEND = Path(__file__).resolve().parents[1]


def test_curriculum_is_publishable():
    rows = json.loads((BACKEND / "app/data/dictionary-curriculum.json").read_text(encoding="utf8"))
    by_name = {row["name"].casefold(): row for row in rows}
    assert len(rows) == len(by_name)
    assert {row["section"] for row in rows} == {"python", "structures", "algorithms", "techniques"}
    for row in rows:
        assert 0 < len(row["name"]) <= 100
        assert 0 < len(row["summary"]) <= 300
        assert row["description"].strip()
        assert all(value == value.strip() for value in row.values())

    supplied = json.loads((BACKEND / "migrations/design/base_concepts.json").read_text(encoding="utf8"))
    sections = {"PYTHON": "python", "DATA_STRUCTURE": "structures", "ALGORITHM": "algorithms"}
    for name, category, summary, description, _source in supplied:
        assert by_name[name.casefold()] == {
            "name": name, "section": sections[category], "summary": summary, "description": description,
        }
