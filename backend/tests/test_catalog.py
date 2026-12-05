import copy
import json
import shutil
from pathlib import Path

import pytest

from backend.migrations import catalog


MANIFEST = Path(__file__).resolve().parents[2] / "content" / "manifest.json"


@pytest.fixture
def sample(tmp_path):
    form = "placement/sample-v1.json"
    projects = [f"projects/sample-{name}-v1.json" for name in ("pocket-money", "market-list", "scoreboard")]
    for relative in [form, *projects]:
        destination = tmp_path / relative
        destination.parent.mkdir(exist_ok=True)
        shutil.copyfile(MANIFEST.parent / relative, destination)
    manifest = tmp_path / "manifest.json"
    save(manifest, {"placementForm": form, "projects": projects})
    return manifest


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def save(path, document):
    path.write_text(json.dumps(document, ensure_ascii=False), encoding="utf-8")


def test_active_manifest_is_publishable():
    release = catalog.load_catalog(MANIFEST)
    assert release.form and release.projects


def test_sample_catalog_has_three_reachable_levels_and_all_question_kinds(sample):
    release = catalog.load_catalog(sample)
    assert [band["minScore"] for band in release.form["bands"]] == [0, 2, 3]
    assert [question["correctIndex"] for question in release.form["questions"]] == [1, 0, 2]
    assert {step["quiz"]["kind"] for project in release.projects for step in project["steps"]} == {
        "blank", "order", "choice",
    }


@pytest.mark.parametrize(("field", "value"), [
    ("version", True), ("version", 0), ("slug", "x'--"), ("title", "  "),
    ("isSample", 1), ("extra", False), ("steps", []),
])
def test_invalid_project_fields_are_rejected(sample, field, value):
    path = sample.parent / read(sample)["projects"][0]
    project = read(path)
    project[field] = value
    save(path, project)
    with pytest.raises(ValueError):
        catalog.load_catalog(sample)


@pytest.mark.parametrize("defect", [
    "duplicate step", "duplicate quiz", "bad permutation", "boolean choice index",
    "missing choice", "blank choices", "duplicate choices",
])
def test_quiz_and_step_validation(sample, defect):
    path = sample.parent / read(sample)["projects"][1]
    project = read(path)
    first, second = project["steps"]
    if defect == "duplicate step":
        second["id"] = first["id"]
    elif defect == "duplicate quiz":
        second["quiz"]["id"] = first["quiz"]["id"]
    elif defect == "bad permutation":
        second["quiz"]["answer"] = [0, 0, 1]
    elif defect == "boolean choice index":
        second["quiz"]["answer"] = [True, 2, 0]
    elif defect == "missing choice":
        second["quiz"].pop("choices")
    elif defect == "blank choices":
        first["quiz"]["choices"] = ["a", "b"]
    elif defect == "duplicate choices":
        second["quiz"]["choices"][1] = second["quiz"]["choices"][0]
    save(path, project)
    with pytest.raises(ValueError):
        catalog.load_catalog(sample)


@pytest.mark.parametrize("defect", [
    "missing zero", "duplicate cutoff", "unreachable band", "wrong levels", "unknown project",
    "duplicate project ref", "duplicate question", "invalid answer", "duplicate manifest entry",
    "path escape", "duplicate JSON key", "legacy collision",
])
def test_form_and_reference_validation(sample, defect):
    manifest = read(sample)
    form_path = sample.parent / manifest["placementForm"]
    form = read(form_path)
    bands = form["bands"]
    if defect == "missing zero":
        bands[0]["minScore"] = 1
    elif defect == "duplicate cutoff":
        bands[1]["minScore"] = 0
    elif defect == "unreachable band":
        bands[2]["minScore"] = len(form["questions"]) + 1
    elif defect == "wrong levels":
        bands[1]["level"] = "beginner"
    elif defect == "unknown project":
        bands[1]["projectVersion"] = 99
    elif defect == "duplicate project ref":
        bands[1]["projectSlug"] = bands[0]["projectSlug"]
    elif defect == "duplicate question":
        form["questions"].append(copy.deepcopy(form["questions"][0]))
    elif defect == "invalid answer":
        form["questions"][0]["correctIndex"] = True
    elif defect == "duplicate manifest entry":
        manifest["projects"].append(manifest["projects"][0])
    elif defect == "path escape":
        manifest["projects"][0] = "../outside.json"
    elif defect == "legacy collision":
        path = sample.parent / manifest["projects"][0]
        project = read(path)
        project["slug"] = bands[0]["projectSlug"] = "lunch-total"
        save(path, project)
    save(sample, manifest)
    save(form_path, form)
    if defect == "duplicate JSON key":
        sample.write_text('{"projects":[],"projects":[],"placementForm":"a.json"}', encoding="utf-8")
    with pytest.raises(ValueError):
        catalog.load_catalog(sample)


def test_canonical_documents_preserve_unicode_quotes_and_key_order():
    text = "김's \\ 메뉴\n🍱"
    assert catalog.canonical({"z": 3, "a": text}) == catalog.canonical({"a": text, "z": 3})
    assert json.loads(catalog.canonical({"a": text})) == {"a": text}
    encoded = catalog.sql_text(text)
    assert text not in encoded and text.encode("utf-8").hex() in encoded
