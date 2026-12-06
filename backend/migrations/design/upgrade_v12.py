"""In-place upgrade for the two independently provisioned design databases."""

import ast
from hashlib import sha256
import json
import re


class UpgradeError(Exception):
    pass


# Only these table signatures change between the reviewed releases. A partially
# completed upgrade can resume after any committed MariaDB DDL statement.
V11 = {
    "problems": "c48b5549a10a9350c6c4613a6937c8bceddf9767c24d48356a7f1bbaa6bb6ac9",
    "problem_attempts": "6c6650075148a340ebf654e9be42ee0350d415f9e767d4d042dfa0a02f117a74",
    "ai_logs": "6d6aa5d9f2c7ff23c96f72d01b0cab928963f356ca7bc028f63d03cf776f0bef",
}
STAGED_PROBLEMS = "29a389779fb2010855e601fb26655c729933b4c5ea883db865fd7f7a8c8c6347"


def load_metadata(path):
    if path is None:
        return {}
    try:
        entries = json.loads(path.read_text(encoding="utf-8-sig"))
        if not isinstance(entries, list):
            raise ValueError
        result = {}
        for entry in entries:
            key = entry["problem_id"]
            if type(key) is not int or key < 1 or key in result:
                raise ValueError
            result[key] = entry
        return result
    except (OSError, UnicodeError, KeyError, ValueError, TypeError) as exc:
        raise UpgradeError("Expected a JSON array of reviewed metadata with unique numeric problem_id values.") from exc


def source_hash(row):
    return sha256(json.dumps(row[1:], ensure_ascii=False, separators=(",", ":")).encode("utf-8")).hexdigest()


def backfill_values(row, metadata):
    problem_id, kind, _, template, _, _ = row
    entry = metadata.get(problem_id, {})
    digest = source_hash(row)
    if entry.get("source_sha256") != digest:
        raise UpgradeError(f"Supply reviewed metadata for problem_id={problem_id} with source_sha256={digest}.")
    template = entry.get("code_template", template)
    signature = entry.get("function_signature")
    line = entry.get("blank_line")
    tests = entry.get("tests")
    if not isinstance(tests, list) or not tests:
        raise UpgradeError(f"Missing reviewed tests for problem_id={problem_id}.")
    for test in tests:
        try:
            statements = ast.parse(test, mode="exec").body if isinstance(test, str) else []
        except (ValueError, SyntaxError):
            statements = []
        if len(statements) != 1 or not isinstance(statements[0], ast.Assert):
            raise UpgradeError(f"Expected one Python assert per test for problem_id={problem_id}.")
    if signature is not None or kind == "FUNCTION_WRITE":
        if not isinstance(signature, str) or not signature.strip() or len(signature) > 300:
            raise UpgradeError(f"Invalid function_signature for problem_id={problem_id}.")
    if template is not None and not isinstance(template, str):
        raise UpgradeError(f"Invalid code_template for problem_id={problem_id}.")
    if line is not None or kind == "FILL_BLANK":
        lines = (template or "").splitlines()
        if type(line) is not int or not 1 <= line <= min(len(lines), 65535) or "____" not in lines[line - 1]:
            raise UpgradeError(f"Invalid blank_line for problem_id={problem_id}.")
    return template, signature, line, json.dumps(tests, ensure_ascii=False)


def clause(ddl, name):
    # Copy a complete column/constraint definition from the canonical CREATE.
    match = re.search(r"^  (" + name + r"\s+.*?)(?=\n  \S|\n\) ENGINE=)", ddl, re.M | re.S)
    if not match:
        raise UpgradeError(f"Missing v1.2 definition for {name}.")
    return match[1].rstrip(",")


def changes(definitions):
    problems = definitions["problems"]
    attempts = definitions["problem_attempts"]
    return {
        "problems": [
            "MODIFY COLUMN " + clause(problems, "code_template"),
            "ADD COLUMN " + clause(problems, "function_signature") + " AFTER code_template",
            "ADD COLUMN " + clause(problems, "blank_line") + " AFTER function_signature",
            "ADD COLUMN " + clause(problems, "tests") + " AFTER model_answer",
            "MODIFY COLUMN " + clause(problems, "rubric"),
            "DROP CONSTRAINT ck_problems_json",
            "ADD " + clause(problems, "CONSTRAINT ck_problems_json"),
        ],
        "problem_attempts": [
            "ADD COLUMN " + clause(attempts, "test_result") + " AFTER verdict",
            "MODIFY COLUMN " + clause(attempts, "grading_detail"),
            "DROP CONSTRAINT ck_pa_json",
            "ADD " + clause(attempts, "CONSTRAINT ck_pa_json"),
        ],
        "ai_logs": ["MODIFY COLUMN " + clause(definitions["ai_logs"], "prompt_type")],
    }


def required_rows(cursor, staged=False):
    where = ("(problem_type='FILL_BLANK' AND (blank_line IS NULL OR tests IS NULL)) OR "
             "(problem_type='FUNCTION_WRITE' AND (function_signature IS NULL OR tests IS NULL))"
             if staged else "problem_type IN ('FILL_BLANK','FUNCTION_WRITE')")
    cursor.execute("SELECT problem_id,problem_type,question,code_template,model_answer,intent "
                   f"FROM problems WHERE {where} ORDER BY problem_id FOR UPDATE")
    return cursor.fetchall()


def upgrade(connection, cursor, actual, reference, definitions, metadata):
    if actual is None or actual.keys() != reference.keys():
        raise UpgradeError("The upgrade requires a complete existing design schema.")
    if actual == reference:
        return
    old_problems = actual["problems"] == V11["problems"]
    pending_problems = actual["problems"] != reference["problems"]
    alterations = changes(definitions)
    if pending_problems:
        # Check all source bindings before the first durable change. Repeat with
        # row locks after DDL, which commits implicitly and releases prior locks.
        connection.begin()
        for row in required_rows(cursor, staged=not old_problems):
            backfill_values(row, metadata)
        connection.commit()
        if old_problems:
            cursor.execute("ALTER TABLE problems " + ", ".join(alterations["problems"]))
        connection.begin()
        for row in required_rows(cursor, staged=True):
            values = backfill_values(row, metadata)
            cursor.execute("UPDATE problems SET code_template=%s,function_signature=%s,blank_line=%s,tests=%s "
                           "WHERE problem_id=%s", (*values, row[0]))
        connection.commit()
        checks = [clause(definitions["problems"], "CONSTRAINT " + name)
                  for name in ("ck_problems_blank", "ck_problems_func")]
        cursor.execute("ALTER TABLE problems ADD " + ", ADD ".join(checks))
    for table in ("problem_attempts", "ai_logs"):
        if actual[table] != reference[table]:
            cursor.execute(f"ALTER TABLE {table} " + ", ".join(alterations[table]))
