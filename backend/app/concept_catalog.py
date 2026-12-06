"""Read the shared dictionary from the schema selected for the current rollout."""

import os


def public_concepts(cursor, *, names_only=False):
    if os.getenv("CODEGANG_CATALOG_ENABLED") == "1":
        columns = "name" if names_only else "name, summary, description"
        cursor.execute(f"SELECT {columns} FROM codegang.concepts WHERE is_verified = TRUE ORDER BY concept_id")
    else:
        columns = "title" if names_only else "title, '', description"
        cursor.execute(f"SELECT {columns} FROM concepts ORDER BY concept_id")
    return cursor.fetchall()
