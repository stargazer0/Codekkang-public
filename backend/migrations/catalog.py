"""Read, validate and publish one self-contained learning catalog release."""

from dataclasses import dataclass
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

from backend.app.integrations import coursework_runner


MAX_VERSION = 2**32 - 1
LEVELS = ("beginner", "basic", "intermediate")
IDENTIFIER = re.compile(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*")


@dataclass
class Catalog:
    form: dict
    projects: list[dict]
    concepts: list[dict]
    # (project slug, project version, step ID, quiz ID, principal concept ID).
    mappings: list[tuple[str, int, str, str, str]]
    candidates: list[tuple[str, str, int]]


def canonical(document):
    return json.dumps(document, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def _read(path):
    if path.stat().st_size > 1024 * 1024:
        raise ValueError(f"{path} exceeds the 1 MiB document limit.")
    try:
        return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_unique_keys)
    except ValueError as exc:
        raise ValueError(f"{path}: {exc}") from exc


def _keys(value, names, where):
    if not isinstance(value, dict) or set(value) != set(names.split()):
        raise ValueError(f"{where} must contain exactly these fields: {names}")


def _number(value, minimum, maximum, where):
    if type(value) is not int or not minimum <= value <= maximum:
        raise ValueError(f"{where} must be an integer between {minimum} and {maximum}.")


def _text(value, where, max_chars=65535):
    if (not isinstance(value, str) or not value.strip() or len(value) > max_chars
            or len(value.encode("utf-8")) > 65535):
        raise ValueError(f"{where} must contain nonblank UTF-8 text within the field limit.")


def _id(value, where):
    if not isinstance(value, str) or len(value) > 64 or not IDENTIFIER.fullmatch(value):
        raise ValueError(f"{where} must be a lowercase ASCII identifier of 1 to 64 characters.")


def _items(value, where, minimum=1):
    if not isinstance(value, list) or not minimum <= len(value) <= 100:
        raise ValueError(f"{where} must have {minimum} to 100 items.")


def _unique(values, where):
    if len(values) != len(set(values)):
        raise ValueError(f"{where} contains duplicates.")


def _header(doc, where):
    _number(doc["version"], 1, MAX_VERSION, f"{where}.version")
    _text(doc["title"], f"{where}.title", 255)
    if type(doc["isSample"]) is not bool:
        raise ValueError(f"{where}.isSample must be true or false.")


def _attribution(item, where):
    credit = item["attribution"]
    path = f"{where}.attribution"
    _keys(credit, "provider title url revision license licenseUrl noticeUrl changes", path)
    for field, value in credit.items():
        _text(value, f"{path}.{field}", 2000)
    for field in ("url", "licenseUrl"):
        url = urlsplit(credit[field])
        if url.scheme != "https" or not url.hostname or url.username is not None:
            raise ValueError(f"{path}.{field} must be an absolute HTTPS URL.")
    notice = credit["noticeUrl"]
    if not re.fullmatch(r"/static/licenses/[-a-zA-Z0-9_./]+", notice) or ".." in notice.split("/"):
        raise ValueError(f"{path}.noticeUrl must point into /static/licenses/.")


def _choices(doc, where):
    choices = doc["choices"]
    _items(choices, f"{where}.choices", 2)
    for choice in choices:
        _text(choice, f"{where}.choices")
    _unique(choices, f"{where}.choices")


def _quiz(quiz, where):
    kind = quiz.get("kind") if isinstance(quiz, dict) else None
    if kind not in ("choice", "blank", "order", "function"):
        raise ValueError(f"{where}.kind must be choice, blank, order or function.")
    fields = "id kind prompt answer"
    if kind == "function":
        fields += " signature tests"
    elif kind != "blank":
        fields += " choices"
    _keys(quiz, fields, where)
    _id(quiz["id"], f"{where}.id")
    _text(quiz["prompt"], f"{where}.prompt")
    if kind == "function":
        _function_quiz(quiz, where)
        return
    if kind == "blank":
        _text(quiz["answer"], f"{where}.answer", 255)
        return
    _choices(quiz, where)
    count = len(quiz["choices"])
    if kind == "choice":
        _number(quiz["answer"], 0, count - 1, f"{where}.answer")
    else:
        answer = quiz["answer"]
        if (not isinstance(answer, list) or not all(type(item) is int for item in answer)
                or sorted(answer) != list(range(count))):
            raise ValueError(f"{where}.answer must be a complete permutation of the choice indices.")


def _function_quiz(quiz, where):
    _text(quiz["signature"], f"{where}.signature", 255)
    _text(quiz["answer"], f"{where}.answer", coursework_runner.MAX_SOURCE)
    tests = quiz["tests"]
    if not isinstance(tests, list) or not 1 <= len(tests) <= coursework_runner.MAX_TESTS:
        raise ValueError(f"{where}.tests requires 1 to {coursework_runner.MAX_TESTS} function tests.")
    for test in tests:
        _text(test, f"{where}.test", 1600)
    _unique(tests, f"{where}.tests")
    try:
        signature = coursework_runner.signature(coursework_runner.function(quiz["answer"]))
        result = coursework_runner.run_tests(quiz["answer"], tests)
    except (SyntaxError, coursework_runner.UnsupportedProgram) as exc:
        raise ValueError(f"{where} contains an unsupported reference function or test.") from exc
    if signature != quiz["signature"] or result["passed"] != len(tests):
        raise ValueError(f"{where} requires a matching signature and a reference function passing every test.")


def _explanation(task, where):
    _keys(task, "id prompt rubric", where)
    _id(task["id"], f"{where}.id")
    _text(task["prompt"], f"{where}.prompt", 4000)
    rubric = task["rubric"]
    _keys(rubric, "version criteria", f"{where}.rubric")
    _number(rubric["version"], 1, MAX_VERSION, f"{where}.rubric.version")
    criteria = rubric["criteria"]
    if not isinstance(criteria, list) or not 1 <= len(criteria) <= 8:
        raise ValueError(f"{where}.rubric requires 1 to 8 criteria.")
    for criterion in criteria:
        _keys(criterion, "id title description maxPoints", f"{where}.criterion")
        _id(criterion["id"], f"{where}.criterion.id")
        _text(criterion["title"], f"{where}.criterion.title", 120)
        _text(criterion["description"], f"{where}.criterion.description", 2000)
        _number(criterion["maxPoints"], 1, 100, f"{where}.criterion.maxPoints")
    _unique([criterion["id"] for criterion in criteria], f"{where} criterion IDs")


def _project(doc, where):
    fields = "slug version title isSample steps"
    if isinstance(doc, dict) and doc.get("isSample") is False:
        fields += " attribution"
    if isinstance(doc, dict) and "nextLevel" in doc:
        fields += " nextLevel"
        if doc["nextLevel"] not in ("BEGINNER", "INTERMEDIATE"):
            raise ValueError(f"{where}.nextLevel must be BEGINNER or INTERMEDIATE.")
    _keys(doc, fields, where)
    _header(doc, where)
    if not doc["isSample"]:
        _attribution(doc, where)
    _id(doc["slug"], f"{where}.slug")
    if (doc["slug"], doc["version"]) == ("lunch-total", 1):
        raise ValueError("lunch-total version 1 is reserved for the existing demo.")
    _items(doc["steps"], f"{where}.steps")
    for index, step in enumerate(doc["steps"]):
        path = f"{where}.steps[{index}]"
        fields = "id title code concept hint quiz"
        has_concept = isinstance(step, dict) and "conceptId" in step
        has_explanation = isinstance(step, dict) and "explanation" in step
        _keys(step, fields + (" conceptId" if has_concept else "") + (" explanation" if has_explanation else ""), path)
        if has_concept:
            _id(step["conceptId"], f"{path}.conceptId")
        _id(step["id"], f"{path}.id")
        _text(step["title"], f"{path}.title", 255)
        for field in ("code", "concept", "hint"):
            _text(step[field], f"{path}.{field}")
        _quiz(step["quiz"], f"{path}.quiz")
        if has_explanation:
            _explanation(step["explanation"], f"{path}.explanation")
    if "nextLevel" in doc:
        task = {"BEGINNER": "blank", "INTERMEDIATE": "function"}[doc["nextLevel"]]
        kinds = [step["quiz"]["kind"] for step in doc["steps"]]
        if kinds[0] != task or any(kind not in (task, "choice") for kind in kinds):
            raise ValueError(f"{where}.nextLevel requires a primary {task} task and optional choice checks.")
    _unique([step["id"] for step in doc["steps"]], f"{where} step IDs")
    question_ids = [step["quiz"]["id"] for step in doc["steps"]]
    question_ids.extend(step["explanation"]["id"] for step in doc["steps"] if "explanation" in step)
    _unique(question_ids, f"{where} question IDs")


def _form(doc, where):
    _keys(doc, "version title isSample questions bands", where)
    _header(doc, where)
    _items(doc["questions"], f"{where}.questions", 2)
    for index, question in enumerate(doc["questions"]):
        path = f"{where}.questions[{index}]"
        fields = "id prompt choices correctIndex"
        if not doc["isSample"]:
            fields += " attribution"
        _keys(question, fields, path)
        if not doc["isSample"]:
            _attribution(question, path)
        _id(question["id"], f"{path}.id")
        _text(question["prompt"], f"{path}.prompt")
        _choices(question, path)
        _number(question["correctIndex"], 0, len(question["choices"]) - 1, f"{path}.correctIndex")
    _unique([q["id"] for q in doc["questions"]], f"{where} question IDs")
    bands = doc["bands"]
    if not isinstance(bands, list) or len(bands) != len(LEVELS):
        raise ValueError(f"{where}.bands must cover all three levels.")
    previous = -1
    for band, level in zip(bands, LEVELS):
        path = f"{where}.bands[{level}]"
        _keys(band, "minScore level projectSlug projectVersion", path)
        if band["level"] != level:
            raise ValueError(f"{path}.level must be {level}.")
        maximum = 0 if previous == -1 else len(doc["questions"])
        _number(band["minScore"], previous + 1, maximum, f"{path}.minScore")
        previous = band["minScore"]
        _id(band["projectSlug"], f"{path}.projectSlug")
        _number(band["projectVersion"], 1, MAX_VERSION, f"{path}.projectVersion")
    refs = [(band["projectSlug"], band["projectVersion"]) for band in bands]
    _unique([slug for slug, version in refs], f"{where} placement project slugs")
    return set(refs)


def _document_path(root, relative):
    if not isinstance(relative, str) or not relative.endswith(".json") or "\\" in relative:
        raise ValueError("Manifest paths must be relative .json paths with forward slashes.")
    source = Path(relative)
    if source.is_absolute() or source.drive or ".." in source.parts:
        raise ValueError(f"Invalid manifest-relative path: {relative}")
    path = (root / source).resolve()
    if not path.is_relative_to(root):
        raise ValueError(f"Path is outside the catalog: {relative}")
    return path


def _reference(value, where):
    _id(value["projectSlug"], f"{where}.projectSlug")
    _number(value["projectVersion"], 1, MAX_VERSION, f"{where}.projectVersion")
    return value["projectSlug"], value["projectVersion"]


def _concept_registry(path):
    registry = _read(path)
    _keys(registry, "concepts legacyMappings", str(path))
    if not isinstance(registry["concepts"], list) or not registry["concepts"]:
        raise ValueError("concepts must be a nonempty list.")
    for entry in registry["concepts"]:
        _keys(entry, "id title description", "concept")
        _id(entry["id"], "concept.id")
        _text(entry["title"], "concept.title", 255)
        _text(entry["description"], "concept.description")
    ids = [entry["id"] for entry in registry["concepts"]]
    _unique(ids, "Concept IDs")
    if not isinstance(registry["legacyMappings"], list):
        raise ValueError("legacyMappings must be a list of historical project mappings.")
    archived = {}
    for project in registry["legacyMappings"]:
        _keys(project, "projectSlug projectVersion steps", "legacyMappings entry")
        ref = _reference(project, "legacyMappings entry")
        if ref in archived:
            raise ValueError(f"Duplicate legacy project mapping: {ref}")
        _items(project["steps"], f"{ref} legacy steps")
        entries = {}
        for step in project["steps"]:
            _keys(step, "stepId questionId conceptId", "legacy step")
            for key in step:
                _id(step[key], f"legacy step.{key}")
            if step["conceptId"] not in ids:
                raise ValueError(f"Unknown legacy concept: {step['conceptId']}")
            if step["stepId"] in entries:
                raise ValueError(f"Duplicate legacy step: {step['stepId']}")
            entries[step["stepId"]] = step["questionId"], step["conceptId"]
        _unique([item[0] for item in entries.values()], f"{ref} legacy quiz IDs")
        archived[ref] = entries
    return registry["concepts"], archived


def load_catalog(manifest_path):
    manifest_path = Path(manifest_path).resolve()
    manifest = _read(manifest_path)
    _keys(manifest, "placementForm projects practiceProjects concepts candidates", str(manifest_path))
    _items(manifest["projects"], f"{manifest_path}.projects")
    _items(manifest["practiceProjects"], f"{manifest_path}.practiceProjects", 0)
    root = manifest_path.parent
    form_path = _document_path(root, manifest["placementForm"])
    form = _read(form_path)
    references = _form(form, str(form_path))
    concepts, mappings = _concept_registry(_document_path(root, manifest["concepts"]))
    concept_ids = {entry["id"] for entry in concepts}
    projects = []
    for relative in manifest["projects"] + manifest["practiceProjects"]:
        path = _document_path(root, relative)
        project = _read(path)
        _project(project, str(path))
        if not form["isSample"] and project["isSample"]:
            raise ValueError(f"{path}: a licensed release cannot assign or recommend a sample project.")
        ref = project["slug"], project["version"]
        if not form["isSample"] and ref in references and any(
            step["quiz"]["kind"] == "function" for step in project["steps"]
        ):
            raise ValueError(f"{path}: initial placement cannot bypass the function qualification.")
        legacy = mappings.get(ref, {})
        steps = {}
        for step in project["steps"]:
            step_id, quiz_id = step["id"], step["quiz"]["id"]
            concept_id = step.get("conceptId")
            if concept_id is None and step_id in legacy:
                concept_id = legacy[step_id][1]
            if concept_id not in concept_ids:
                raise ValueError(f"{path}: missing or unknown concept for {step_id}.")
            steps[step_id] = quiz_id, concept_id
        if legacy and legacy != steps:
            raise ValueError(f"{path}: step/quiz IDs or concepts disagree with legacyMappings.")
        mappings[ref] = steps
        projects.append(project)
    supplied = [(project["slug"], project["version"]) for project in projects]
    _unique(supplied, "Manifest project versions")
    boundary = len(manifest["projects"])
    if set(supplied[:boundary]) != references:
        raise ValueError("Manifest projects and form references must match.")
    _keys(manifest["candidates"], " ".join(LEVELS), "candidates")
    by_ref = dict(zip(supplied, projects))
    levels_by_slug = {}
    for band in form["bands"]:
        ref = band["projectSlug"], band["projectVersion"]
        # A top diagnostic score earns a function check. Its introductory
        # project can also serve as a beginner recommendation for other learners.
        if not form["isSample"] and band["level"] == "intermediate" and by_ref[ref].get("nextLevel") == "BEGINNER":
            continue
        levels_by_slug[ref[0]] = band["level"]
    candidates = []
    for level, group in manifest["candidates"].items():
        _items(group, f"candidates.{level}", 0)
        refs = []
        for candidate in group:
            _keys(candidate, "projectSlug projectVersion", "candidate")
            refs.append(_reference(candidate, "candidate"))
        _unique([slug for slug, version in refs], f"{level} candidate slugs")
        if not set(refs).issubset(supplied):
            raise ValueError(f"{level} candidates refer to unpublished projects.")
        for slug, version in refs:
            next_level = by_ref[slug, version].get("nextLevel")
            if not form["isSample"] and next_level and (level == "intermediate") != (next_level == "INTERMEDIATE"):
                raise ValueError(f"Project {slug}: candidate level conflicts with the course's nextLevel.")
            if levels_by_slug.setdefault(slug, level) != level:
                raise ValueError(f"Project {slug} is assigned to conflicting levels in this release.")
        candidates.extend((level, *ref) for ref in refs)
    candidate_refs = {(slug, version) for level, slug, version in candidates}
    if not set(supplied[boundary:]).issubset(candidate_refs):
        raise ValueError("Each practice project must be reachable from the active candidates.")
    rows = [(*ref, step_id, *item) for ref, steps in mappings.items() for step_id, item in steps.items()]
    return Catalog(form, projects, concepts, rows, candidates)


def sql_text(text):
    # No content characters reach the client's SQL tokenizer, even in code snippets.
    return f"CONVERT(UNHEX('{text.encode('utf-8').hex()}') USING utf8mb4)"


def _publish_personalization(release):
    concept_rows = ",\n".join(
        "(" + ", ".join(sql_text(entry[key]) for key in ("id", "title", "description")) + ")"
        for entry in release.concepts
    )
    mapping_rows = ",\n".join(
        f"({sql_text(slug)}, {version}, {sql_text(step)}, {sql_text(quiz)}, {sql_text(concept)})"
        for slug, version, step, quiz, concept in release.mappings
    )
    candidate_rows = ",\n".join(
        f"({sql_text(level)}, {sql_text(slug)}, {version})" for level, slug, version in release.candidates
    )
    insert_candidates = (
        f"INSERT INTO recommendation_candidates (level, project_slug, version) VALUES {candidate_rows};"
        if candidate_rows else ""
    )
    return f"""
INSERT INTO concepts (concept_id, title, description) VALUES {concept_rows}
ON DUPLICATE KEY UPDATE title = VALUES(title), description = VALUES(description);

-- Temporary-table DDL leaves the publication transaction open.
CREATE TEMPORARY TABLE incoming_step_concepts LIKE step_concepts;
INSERT INTO incoming_step_concepts (project_slug, version, step_id, question_id, concept_id)
VALUES {mapping_rows};

DELIMITER |
IF EXISTS (
    SELECT 1 FROM incoming_step_concepts m
    JOIN project_versions p ON p.slug=m.project_slug AND p.version=m.version
    LEFT JOIN questions q ON q.project_slug=m.project_slug AND q.version=m.version
        AND q.step_id=m.step_id AND q.question_id=m.question_id
    LEFT JOIN course_projects c ON c.slug=m.project_slug AND c.version=m.version
    WHERE q.question_id IS NULL AND (c.slug IS NULL OR
        JSON_CONTAINS(c.document, JSON_OBJECT('id', m.step_id, 'quiz', JSON_OBJECT('id', m.question_id)), '$.steps') = 0)
) THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Concept mapping does not match the stored step and quiz';
END IF|
IF EXISTS (
    SELECT 1 FROM incoming_step_concepts m JOIN step_concepts old
        USING (project_slug, version, step_id)
    WHERE old.question_id <> m.question_id OR old.concept_id <> m.concept_id
) THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Published step concept changed; publish a new project version';
END IF|
DELIMITER ;
INSERT INTO step_concepts (project_slug, version, step_id, question_id, concept_id)
SELECT m.project_slug, m.version, m.step_id, m.question_id, m.concept_id
FROM incoming_step_concepts m JOIN steps s USING (project_slug, version, step_id)
LEFT JOIN step_concepts old USING (project_slug, version, step_id)
WHERE old.step_id IS NULL;
DELIMITER |
IF EXISTS (
    SELECT 1 FROM steps s LEFT JOIN step_concepts m USING (project_slug, version, step_id)
    WHERE m.step_id IS NULL
) THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Unmapped published steps; add their legacyMappings to the concept registry';
END IF|
DELIMITER ;
DELETE FROM recommendation_candidates;
{insert_candidates}
"""


def publication_sql(release):
    """Run inside the provisioner's transaction and named lock (MariaDB batch client)."""
    chunks = ["DELIMITER |"]
    for project in release.projects:
        slug = sql_text(project["slug"])
        version = project["version"]
        title = sql_text(project["title"])
        identity = f"slug = {slug} AND version = {version}"
        document = sql_text(canonical(project))
        chunks.append(f"""
SET @course_document = {document}|
IF EXISTS (SELECT 1 FROM course_projects WHERE {identity}) THEN
    IF EXISTS (SELECT 1 FROM course_projects WHERE {identity} AND BINARY document <> BINARY @course_document) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Course version already exists with different content';
    END IF;
ELSE
    IF EXISTS (SELECT 1 FROM project_versions WHERE {identity}) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Course version collides with existing project';
    END IF;
    INSERT INTO project_versions (slug, version, title) VALUES ({slug}, {version}, {title});
    INSERT INTO course_projects (slug, version, document) VALUES ({slug}, {version}, @course_document);""")
        rows = []
        for step in project["steps"]:
            fields = [sql_text(step[key]) for key in ("id", "title", "code", "concept", "hint")]
            rows.append(f"({slug}, {version}, {', '.join(fields)})")
        chunks.extend([
            "    INSERT INTO steps (project_slug, version, step_id, title, code, concept, hint) VALUES",
            ",\n".join(rows) + ";",
            "END IF|",
        ])
    version = release.form["version"]
    chunks.append(f"""
SET @placement_document = {sql_text(canonical(release.form))}|
IF EXISTS (SELECT 1 FROM placement_forms WHERE version = {version}) THEN
    IF EXISTS (SELECT 1 FROM placement_forms WHERE version = {version} AND BINARY document <> BINARY @placement_document) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Placement version already exists with different content';
    END IF;
ELSE
    INSERT INTO placement_forms (version, document) VALUES ({version}, @placement_document);
END IF|
DELIMITER ;
INSERT INTO active_placement (singleton, version) VALUES (1, {version})
ON DUPLICATE KEY UPDATE version = VALUES(version);
""")
    chunks.append(_publish_personalization(release))
    return "\n".join(chunks)
