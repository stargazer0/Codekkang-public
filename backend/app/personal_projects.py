"""Compose a private project preview and pin its learning document on start."""

import hashlib
import json
import unicodedata
from dataclasses import dataclass
from typing import Annotated

from pydantic import BeforeValidator, Field

from .interest_projects import MAX_INTEREST_LENGTH, VARIANT_COUNT, build_project


def _normalize_interest(value):
    if not isinstance(value, str):
        return value
    value = " ".join(unicodedata.normalize("NFC", value).split())
    if any(unicodedata.category(char) in {"Cc", "Cs"} for char in value):
        raise ValueError("Interest contains an unsupported character.")
    return value or None


Interest = Annotated[Annotated[str, Field(max_length=MAX_INTEREST_LENGTH)] | None, BeforeValidator(_normalize_interest)]


def read_interest(cursor, user_id):
    cursor.execute("SELECT interest FROM user_project_interests WHERE user_id = %s", (user_id,))
    row = cursor.fetchone()
    return row[0] if row else None


def save_interest(cursor, user_id, interest):
    # Both writers hold the learner lock. A plain UPDATE needs permission only
    # on interest; MariaDB's duplicate-key form also checks the identity column.
    cursor.execute("SELECT interest FROM user_project_interests WHERE user_id = %s", (user_id,))
    existing = cursor.fetchone()
    if existing is None:
        if interest is not None:
            cursor.execute("INSERT INTO user_project_interests (user_id, interest) VALUES (%s, %s)",
                           (user_id, interest))
    elif existing[0] != interest:
        cursor.execute("UPDATE user_project_interests SET interest = %s WHERE user_id = %s", (interest, user_id))


@dataclass
class PersonalProject:
    interest: str
    sequence: int
    variant: int
    document: dict

    def evidence(self):
        # Bind the preview to the exact exercises without copying answer keys to the decision log.
        encoded = json.dumps(self.document, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
        return {"interest": self.interest, "sequence": self.sequence, "variant": self.variant,
                "documentHash": hashlib.sha256(encoded.encode()).hexdigest()}


def preview_project(cursor, user_id, interest, level):
    # Callers hold the learner lock. A preview cannot consume a variant or change a pin.
    cursor.execute("""
        SELECT COALESCE(MAX(sequence_no) + 1, 0),
               COUNT(CASE WHEN BINARY LOWER(interest) = BINARY LOWER(%s) AND level = %s THEN 1 END)
        FROM interest_projects WHERE user_id = %s
    """, (interest, level, user_id))
    sequence, variant = cursor.fetchone()
    if variant >= VARIANT_COUNT:
        return None
    identity = json.dumps([user_id, int(sequence), interest, level], ensure_ascii=False)
    slug = "interest-" + hashlib.sha256(identity.encode()).hexdigest()[:40]
    document = build_project(interest, level, slug, variant)
    return PersonalProject(interest, int(sequence), variant, document)


def publish_project(cursor, user_id, plan):
    doc = plan.document
    pin = (doc["slug"], doc["version"])
    cursor.execute("INSERT INTO project_versions (slug, version, title) VALUES (%s, %s, %s)",
                   (*pin, doc["title"]))
    cursor.execute("INSERT INTO course_projects (slug, version, document) VALUES (%s, %s, %s)",
                   (*pin, json.dumps(doc, ensure_ascii=False)))
    cursor.executemany("""
        INSERT INTO steps (project_slug, version, step_id, title, code, concept, hint)
        VALUES (%s, %s, %s, %s, %s, %s, %s)
    """, [(*pin, step["id"], step["title"], step["code"], step["concept"], step["hint"])
          for step in doc["steps"]])
    cursor.executemany("""
        INSERT INTO step_concepts (project_slug, version, step_id, question_id, concept_id)
        VALUES (%s, %s, %s, %s, %s)
    """, [(*pin, step["id"], step["quiz"]["id"], step["conceptId"]) for step in doc["steps"]])
    cursor.execute("""
        INSERT INTO interest_projects (user_id, project_slug, version, interest, sequence_no, level)
        VALUES (%s, %s, %s, %s, %s, %s)
    """, (user_id, *pin, plan.interest, plan.sequence, doc["nextLevel"]))
