"""Read the shared dictionary and resolve its entries to vocabulary IDs."""

from dataclasses import dataclass
from functools import cache
from hashlib import sha256
import json
import os
from pathlib import Path
import re
from typing import Literal

from pymysql.err import IntegrityError


Section = Literal["python", "structures", "algorithms", "techniques", "other"]
DESIGN_SECTIONS = {"PYTHON": "python", "DATA_STRUCTURE": "structures", "ALGORITHM": "algorithms"}
# Cards saved from older project versions can have a different display title.
PROJECT_SECTIONS = {"arithmetic": "python", "variables": "python", "list-update": "python",
                    "list-length": "python", "branching": "python", "accumulation": "techniques"}
SNAPSHOT_PREFIX = "dict-"
SNAPSHOT_ID = re.compile(r"dict-[0-9a-f]{48}")


@dataclass(frozen=True)
class DictionaryEntry:
    id: str
    name: str
    section: Section
    summary: str
    description: str


@cache
def load_curriculum():
    path = Path(__file__).with_name("data") / "dictionary-curriculum.json"
    return {row["name"]: row for row in json.loads(path.read_text(encoding="utf-8"))}


def _dictionary_id(name):
    return SNAPSHOT_PREFIX + sha256(name.encode("utf-8")).hexdigest()[:48]


def concept_section(concept_id, name, category=None):
    entry = load_curriculum().get(name)
    if entry:
        return entry["section"]
    return DESIGN_SECTIONS.get(category) or PROJECT_SECTIONS.get(concept_id, "other")


def saved_design_categories(cursor, names):
    if os.getenv("CODEGANG_CATALOG_ENABLED") != "1":
        return {}
    unknown = sorted(set(names).difference(load_curriculum()))
    if not unknown:
        return {}
    placeholders = ", ".join(["%s"] * len(unknown))
    cursor.execute(f"SELECT name, category FROM codegang.concepts WHERE is_verified = TRUE AND name IN ({placeholders})",
                   tuple(unknown))
    return dict(cursor.fetchall())


def coursework_concept_names(cursor):
    if os.getenv("CODEGANG_CATALOG_ENABLED") == "1":
        cursor.execute("SELECT name FROM codegang.concepts WHERE is_verified = TRUE ORDER BY concept_id")
        return cursor.fetchall()
    # Saving a public definition must not add it to other learners' coursework.
    cursor.execute("SELECT concept_id, title FROM concepts ORDER BY concept_id")
    return [(name,) for concept_id, name in cursor.fetchall() if concept_id != _dictionary_id(name)]


def dictionary_entries(cursor):
    curriculum = load_curriculum()
    cursor.execute("SELECT concept_id, title, description FROM concepts ORDER BY concept_id")
    legacy_rows = cursor.fetchall()
    ids = {}
    for concept_id, name, _ in legacy_rows:
        # If a course later introduces an identically named term, keep a public
        # entry's existing snapshot ID, so previously saved cards remain linked.
        if name not in ids or concept_id == _dictionary_id(name):
            ids[name] = concept_id

    if os.getenv("CODEGANG_CATALOG_ENABLED") == "1":
        cursor.execute("""
            SELECT name, category, summary, description FROM codegang.concepts
            WHERE is_verified = TRUE ORDER BY concept_id
        """)
        return [
            DictionaryEntry(id=ids.get(name) or _dictionary_id(name), name=name,
                            section=concept_section(ids.get(name), name, category),
                            summary=summary, description=description)
            for name, category, summary, description in cursor.fetchall()
        ]

    entries = [DictionaryEntry(id=ids.get(name) or _dictionary_id(name), **entry)
               for name, entry in curriculum.items()]
    entries.extend(DictionaryEntry(id=concept_id, name=name, summary="", description=description,
                                   section=concept_section(concept_id, name))
                   for concept_id, name, description in legacy_rows
                   if name not in curriculum and concept_id != _dictionary_id(name))
    return entries


def vocabulary_term(cursor, concept_id):
    """Resolve a course term or capture a first-save snapshot of a published term."""
    if not SNAPSHOT_ID.fullmatch(concept_id):
        cursor.execute("SELECT concept_id, title, description FROM concepts WHERE concept_id = %s",
                       (concept_id,))
        return cursor.fetchone()

    # Verification also applies when an earlier save has materialized the term.
    entry = next((entry for entry in dictionary_entries(cursor) if entry.id == concept_id), None)
    if entry is None:
        return None
    cursor.execute("SELECT concept_id, title, description FROM concepts WHERE concept_id = %s", (concept_id,))
    stored = cursor.fetchone()
    if stored is not None:
        return stored
    row = (entry.id, entry.name, entry.description)
    try:
        cursor.execute("INSERT INTO concepts(concept_id, title, description) VALUES (%s, %s, %s)", row)
    except IntegrityError as error:
        if error.args[0] != 1062:
            raise
        # A concurrent first save won. Read its committed version even if this
        # transaction's earlier consistent read predates that commit.
        cursor.execute("SELECT concept_id, title, description FROM concepts WHERE concept_id = %s LOCK IN SHARE MODE",
                       (concept_id,))
        return cursor.fetchone()
    return row
