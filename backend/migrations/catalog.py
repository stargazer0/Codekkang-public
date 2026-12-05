"""Read, validate and publish one self-contained learning catalog release."""

from dataclasses import dataclass
import json
from pathlib import Path
import re


MAX_VERSION = 2**32 - 1
LEVELS = ("beginner", "basic", "intermediate")
IDENTIFIER = re.compile(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*")


@dataclass
class Catalog:
    form: dict
    projects: list[dict]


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


def _choices(doc, where):
    choices = doc["choices"]
    _items(choices, f"{where}.choices", 2)
    for choice in choices:
        _text(choice, f"{where}.choices")
    _unique(choices, f"{where}.choices")


def _quiz(quiz, where):
    kind = quiz.get("kind") if isinstance(quiz, dict) else None
    if kind not in ("choice", "blank", "order"):
        raise ValueError(f"{where}.kind must be choice, blank or order.")
    fields = "id kind prompt answer"
    _keys(quiz, fields if kind == "blank" else fields + " choices", where)
    _id(quiz["id"], f"{where}.id")
    _text(quiz["prompt"], f"{where}.prompt")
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


def _project(doc, where):
    _keys(doc, "slug version title isSample steps", where)
    _header(doc, where)
    _id(doc["slug"], f"{where}.slug")
    if (doc["slug"], doc["version"]) == ("lunch-total", 1):
        raise ValueError("lunch-total version 1 is reserved for the existing demo.")
    _items(doc["steps"], f"{where}.steps")
    for index, step in enumerate(doc["steps"]):
        path = f"{where}.steps[{index}]"
        _keys(step, "id title code concept hint quiz", path)
        _id(step["id"], f"{path}.id")
        _text(step["title"], f"{path}.title", 255)
        for field in ("code", "concept", "hint"):
            _text(step[field], f"{path}.{field}")
        _quiz(step["quiz"], f"{path}.quiz")
    _unique([step["id"] for step in doc["steps"]], f"{where} step IDs")
    _unique([step["quiz"]["id"] for step in doc["steps"]], f"{where} quiz IDs")


def _form(doc, where):
    _keys(doc, "version title isSample questions bands", where)
    _header(doc, where)
    _items(doc["questions"], f"{where}.questions", 2)
    for index, question in enumerate(doc["questions"]):
        path = f"{where}.questions[{index}]"
        _keys(question, "id prompt choices correctIndex", path)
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
    _unique(refs, f"{where} project references")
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


def load_catalog(manifest_path):
    manifest_path = Path(manifest_path).resolve()
    manifest = _read(manifest_path)
    _keys(manifest, "placementForm projects", str(manifest_path))
    _items(manifest["projects"], f"{manifest_path}.projects")
    root = manifest_path.parent
    form_path = _document_path(root, manifest["placementForm"])
    form = _read(form_path)
    references = _form(form, str(form_path))
    projects = []
    for relative in manifest["projects"]:
        path = _document_path(root, relative)
        project = _read(path)
        _project(project, str(path))
        projects.append(project)
    supplied = [(project["slug"], project["version"]) for project in projects]
    _unique(supplied, "Manifest project versions")
    if set(supplied) != references:
        raise ValueError(f"Manifest projects and form references must match: {set(supplied) ^ references}")
    return Catalog(form=form, projects=projects)


def sql_text(text):
    # No content characters reach the client's SQL tokenizer, even in code snippets.
    return f"CONVERT(UNHEX('{text.encode('utf-8').hex()}') USING utf8mb4)"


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
    return "\n".join(chunks)
