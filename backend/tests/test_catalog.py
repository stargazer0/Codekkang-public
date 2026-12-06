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
    for relative in [form, *projects, "concepts.json"]:
        destination = tmp_path / relative
        destination.parent.mkdir(exist_ok=True)
        shutil.copyfile(MANIFEST.parent / relative, destination)
    manifest = tmp_path / "manifest.json"
    bands = read(tmp_path / form)["bands"]
    candidates = {b["level"]: [{"projectSlug": b["projectSlug"], "projectVersion": b["projectVersion"]}]
                  for b in bands}
    save(manifest, {"placementForm": form, "projects": projects, "practiceProjects": [],
                    "concepts": "concepts.json", "candidates": candidates})
    return manifest


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def save(path, document):
    path.write_text(json.dumps(document, ensure_ascii=False), encoding="utf-8")


def test_active_manifest_is_publishable():
    release = catalog.load_catalog(MANIFEST)
    assert release.form and release.projects


@pytest.mark.parametrize("defect", ["unknown level", "wrong task", "signature", "test", "answer", "empty tests"])
def test_next_project_function_catalog_contract(defect):
    project = read(MANIFEST.parent / "projects/sample-delivery-fee-v1.json")
    quiz = project["steps"][0]["quiz"]
    if defect == "unknown level":
        project["nextLevel"] = "ADVANCED"
    elif defect == "wrong task":
        project["nextLevel"] = "BEGINNER"
    elif defect == "signature":
        quiz["signature"] = "def different_name(amount):"
    elif defect == "test":
        quiz["tests"] = ["print(123)"]
    elif defect == "answer":
        quiz["answer"] = "def delivery_fee(amount):\n    return 0"
    else:
        quiz["tests"] = []
    with pytest.raises(ValueError):
        catalog._project(project, "fixture")


@pytest.mark.parametrize("levels", [("basic",), catalog.LEVELS])
def test_candidate_pools_may_be_empty(sample, levels):
    manifest = read(sample)
    for level in levels:
        manifest["candidates"][level] = []
    save(sample, manifest)
    release = catalog.load_catalog(sample)
    assert {level for level, slug, version in release.candidates} == set(catalog.LEVELS) - set(levels)
    sql = catalog.publication_sql(release)
    assert "DELETE FROM recommendation_candidates;" in sql
    assert ("INSERT INTO recommendation_candidates" in sql) == bool(release.candidates)


def test_distinct_versions_of_one_slug_cannot_start_two_levels(sample):
    manifest = read(sample)
    form_path = sample.parent / manifest["placementForm"]
    form = read(form_path)
    form["bands"][1]["projectSlug"] = form["bands"][0]["projectSlug"]
    form["bands"][1]["projectVersion"] = 2
    save(form_path, form)
    with pytest.raises(ValueError, match="placement project slugs"):
        catalog.load_catalog(sample)


def test_candidate_and_placement_level_must_agree(sample):
    manifest = read(sample)
    manifest["candidates"]["intermediate"] = manifest["candidates"]["basic"]
    manifest["candidates"]["basic"] = []
    save(sample, manifest)
    with pytest.raises(ValueError, match="conflicting levels"):
        catalog.load_catalog(sample)


def test_practice_candidate_cannot_appear_at_two_levels(sample):
    manifest = read(sample)
    project = read(sample.parent / manifest["projects"][0])
    project["slug"] = "my-practice"
    project["steps"][0]["conceptId"] = "arithmetic"
    save(sample.parent / "practice.json", project)
    manifest["practiceProjects"] = ["practice.json"]
    for level in ("beginner", "basic"):
        manifest["candidates"][level].append({"projectSlug": "my-practice", "projectVersion": 1})
    save(sample, manifest)
    with pytest.raises(ValueError, match="conflicting levels"):
        catalog.load_catalog(sample)


def test_reachable_sample_practice_and_pinned_historical_mappings(tmp_path):
    # Keep this sample-specific acceptance scenario usable after the active
    # manifest begins serving authored lessons with different IDs and levels.
    root = tmp_path / "content"
    shutil.copytree(MANIFEST.parent, root)
    form_path = "placement/sample-v3.json"
    form = read(root / form_path)
    practice_names = {"beginner": ("snack-change", "name-tag"), "basic": ("playlist-add", "team-count"),
                      "intermediate": ("walk-total", "ticket-rule")}
    primary = []
    practice = []
    candidates = {}
    for band in form["bands"]:
        level, slug, version = band["level"], band["projectSlug"], band["projectVersion"]
        primary.append(f"projects/{slug}-v{version}.json")
        candidates[level] = [{"projectSlug": slug, "projectVersion": version}]
        for name in practice_names[level]:
            practice.append(f"projects/sample-{name}-v1.json")
            candidates[level].append({"projectSlug": f"sample-{name}", "projectVersion": 1})
    save(root / "sample-release.json", {"placementForm": form_path, "projects": primary,
         "practiceProjects": practice, "concepts": "concepts.json", "candidates": candidates})
    release = catalog.load_catalog(root / "sample-release.json")
    projects = {(p["slug"], p["version"]): p for p in release.projects}
    mappings = {(slug, version, quiz): concept for slug, version, step, quiz, concept in release.mappings}
    assert mappings["lunch-total", 1, "total"] == "arithmetic"
    for version in (1, 2):
        assert mappings["sample-market-list", version, "append-item"] == "list-update"
        assert mappings["sample-market-list", version, "count-in-order"] == "list-length"
    for band in release.form["bands"]:
        level = band["level"]
        choices = {(slug, v) for rank, slug, v in release.candidates if rank == level}
        start = band["projectSlug"], band["projectVersion"]
        assert start in choices and len(choices - {start}) >= 2
        assert sum(len(projects[ref]["steps"]) for ref in choices) >= 4
    basic_ref = next((b["projectSlug"], b["projectVersion"]) for b in release.form["bands"] if b["level"] == "basic")
    basic = [mappings[basic_ref + (s["quiz"]["id"],)] for s in projects[basic_ref]["steps"]]
    assert basic.count("list-update") == basic.count("list-length") == 2
    other_targets = [
        {mappings[slug, version, s["quiz"]["id"]] for s in projects[slug, version]["steps"]}
        for rank, slug, version in release.candidates if rank == "basic" and (slug, version) != basic_ref
    ]
    assert {"list-update"} in other_targets and {"list-length"} in other_targets


@pytest.mark.parametrize("defect", [
    "unknown candidate", "duplicate candidate", "unreachable practice", "missing level", "unknown concept",
    "duplicate concept", "missing legacy mapping", "legacy quiz mismatch", "duplicate legacy mapping",
    "conflicting inline concept",
])
def test_invalid_personalization_assets_fail_before_publication(sample, defect):
    manifest = read(sample)
    registry_path = sample.parent / manifest["concepts"]
    registry = read(registry_path)
    path = sample.parent / manifest["projects"][0]
    project = read(path)
    legacy = next(e for e in registry["legacyMappings"] if e["projectSlug"] == project["slug"])
    if defect == "unknown candidate":
        manifest["candidates"]["basic"][0]["projectVersion"] = 99
    elif defect == "duplicate candidate":
        manifest["candidates"]["basic"] *= 2
    elif defect == "unreachable practice":
        project["slug"] = "unknown-practice"
        project["steps"][0]["conceptId"] = "variables"
        save(sample.parent / "new.json", project)
        manifest["practiceProjects"].append("new.json")
    elif defect == "missing level":
        del manifest["candidates"]["basic"]
    elif defect == "unknown concept":
        legacy["steps"][0]["conceptId"] = "unlisted"
    elif defect == "duplicate concept":
        registry["concepts"].append(registry["concepts"][0])
    elif defect == "missing legacy mapping":
        registry["legacyMappings"].remove(legacy)
    elif defect == "legacy quiz mismatch":
        legacy["steps"][0]["questionId"] = "other-quiz"
    elif defect == "duplicate legacy mapping":
        registry["legacyMappings"].append(legacy)
    elif defect == "conflicting inline concept":
        project["steps"][0]["conceptId"] = "variables"
        save(path, project)
    save(sample, manifest)
    save(registry_path, registry)
    with pytest.raises(ValueError):
        catalog.load_catalog(sample)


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
