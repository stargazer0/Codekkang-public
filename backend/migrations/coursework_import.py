"""Import and compare a frozen codekkang restore with codegang v1.2 on a marked rehearsal server.

Run: python -m backend.migrations.coursework_import {apply,verify}
Use DESIGN_DB_ADMIN_USER/PASSWORD and an explicit DESIGN_DB_HOST or DESIGN_DB_SOCKET.
The operator provisions coursework_rehearsal.isolation_marker(token CHAR(64) PRIMARY KEY)
and puts the same fresh token in COURSEWORK_REHEARSAL_TOKEN before starting this command.
"""

import argparse
from contextlib import closing
from datetime import datetime
from hashlib import sha256
import json
import os
import re
import sys

import pymysql
from pymysql.cursors import DictCursor


BRIDGE = "coursework_rehearsal"
VERDICTS = {"정답": "CORRECT", "오류": "WRONG", "의도와 다름": "OFF_INTENT"}
JSON_COLUMNS = {"tests", "prompt_input", "rubric", "test_result", "grading_detail"}
BRIDGE_TABLES = {
    "migration_users": """
        legacy_user_id BIGINT UNSIGNED PRIMARY KEY,
        user_id BIGINT UNSIGNED NOT NULL UNIQUE""",
    "migration_assignments": """
        assignment_id CHAR(36) CHARACTER SET ascii COLLATE ascii_bin PRIMARY KEY,
        legacy_user_id BIGINT UNSIGNED NOT NULL,
        project_id BIGINT UNSIGNED NOT NULL UNIQUE, problem_id BIGINT UNSIGNED NOT NULL UNIQUE,
        step_id BIGINT UNSIGNED NOT NULL UNIQUE, latest_code_hash BINARY(32),
        created_at DATETIME(6) NOT NULL,
        FOREIGN KEY (legacy_user_id) REFERENCES migration_users(legacy_user_id)""",
    "migration_submissions": """
        assignment_id CHAR(36) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
        code_hash BINARY(32) NOT NULL, attempt_id BIGINT UNSIGNED NOT NULL UNIQUE,
        created_at DATETIME(6) NOT NULL, completed_at DATETIME(6),
        grading_token CHAR(36) CHARACTER SET ascii COLLATE ascii_bin, lease_until DATETIME(6),
        PRIMARY KEY (assignment_id,code_hash),
        FOREIGN KEY (assignment_id) REFERENCES migration_assignments(assignment_id)""",
    "migration_reservations": """
        assignment_id CHAR(36) CHARACTER SET ascii COLLATE ascii_bin PRIMARY KEY,
        legacy_user_id BIGINT UNSIGNED NOT NULL, created_at DATETIME(6) NOT NULL,
        generation_token CHAR(36) CHARACTER SET ascii COLLATE ascii_bin, lease_until DATETIME(6),
        latest_code_hash BINARY(32),
        FOREIGN KEY (legacy_user_id) REFERENCES migration_users(legacy_user_id)""",
}


class ImportFailure(Exception):
    pass


def function_problem(snapshot):
    problem = snapshot["problem"]
    rubric = snapshot["rubric"]
    return {"problem_type": "FUNCTION_WRITE", "question": problem["story"],
            "code_template": snapshot["starter_code"], "function_signature": problem["signature"],
            "blank_line": snapshot.get("generation", {}).get("blank_line", snapshot.get("blank_line")),
            "intent": problem["intent"], "model_answer": snapshot["solution"],
            "tests": snapshot["tests"], "rubric": rubric["criteria"] if isinstance(rubric, dict) else rubric}


def attempt_fields(code, raw_hash, grade, created_at, completed_at, grading_token):
    if sha256(code.encode("utf-8")).digest() != raw_hash:
        raise ImportFailure("A submission's exact UTF-8 hash differs from its source key.")
    if (grade is None) != (completed_at is None):
        raise ImportFailure("A completion timestamp and grade disagree.")
    normalized = "\n".join(line.rstrip() for line in code.splitlines()).strip()
    status = ("GRADING" if grading_token else "FAILED") if grade is None else "GRADED"
    test_result = None
    evidence = grade.get("run_result") if grade is not None else None
    if evidence is not None:
        failures = evidence.get("failures", evidence.get("failed"))
        if not isinstance(failures, list):
            raise ImportFailure("Recorded tests are missing their failure list.")
        test_result = {"passed": evidence["passed"], "total": evidence["total"],
                       "failed": [entry["test"] if isinstance(entry, dict) else entry for entry in failures],
                       "error": evidence.get("error")}
    return {"submitted_answer": code, "answer_hash": sha256(normalized.encode("utf-8")).hexdigest(),
            "status": status, "score": grade["score"] if grade is not None else None,
            "verdict": VERDICTS[grade["verdict"]] if grade is not None else None,
            "feedback": grade["feedback"] if grade is not None else None,
            "test_result": test_result, "grading_detail": grade,
            "submitted_at": created_at.replace(microsecond=0),
            "graded_at": completed_at.replace(microsecond=0) if completed_at else None}


def encode_special(value):
    if isinstance(value, datetime):
        return value.isoformat(timespec="microseconds")
    if isinstance(value, bytes):
        return value.hex()
    raise TypeError("Unexpected type in migration comparison.")


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
                      default=encode_special, allow_nan=False)


def rows(cursor, sql, params=()):
    cursor.execute(sql, params)
    return cursor.fetchall()


def find(cursor, table, keys, columns="*"):
    where = " AND ".join(f"{name}=%s" for name in keys)
    cursor.execute(f"SELECT {columns} FROM {table} WHERE {where}", tuple(keys.values()))
    return cursor.fetchone()


def insert(cursor, table, values):
    params = [canonical(v) if k in JSON_COLUMNS and v is not None else v for k, v in values.items()]
    placeholders = ", ".join(["%s"] * len(values))
    cursor.execute(f"INSERT INTO {table} ({', '.join(values)}) VALUES ({placeholders})", params)
    return cursor.lastrowid


class Comparison:
    def __init__(self, cursor, apply):
        self.cursor = cursor
        self.apply = apply
        self.source = sha256()
        self.target = sha256()

    def compare(self, table, keys, expected):
        actual = find(self.cursor, table, keys, ", ".join(expected))
        if actual is None:
            raise ImportFailure(f"Mapped row missing in {table}.")
        for name in actual.keys() & JSON_COLUMNS:
            if actual[name] is not None:
                actual[name] = json.loads(actual[name])
        for digest, value in ((self.source, expected), (self.target, actual)):
            digest.update((canonical([table, keys, value]) + "\n").encode("utf-8"))
        if actual != expected:
            raise ImportFailure(f"Restored source and target differ in {table}.")

    def mapping(self, table, keys):
        row = find(self.cursor, f"{BRIDGE}.{table}", keys)
        if row is None and not self.apply:
            raise ImportFailure(f"Missing mapping in {table}.")
        return row

    def user(self, legacy_id):
        keys = {"legacy_user_id": legacy_id}
        table = BRIDGE + ".migration_users"
        identity = {"email": f"legacy-{legacy_id}@coursework-rehearsal.invalid",
                    "nickname": f"legacy-{legacy_id}", "status": "SUSPENDED",
                    "role": "LEARNER", "password_hash": None}
        mapping = self.mapping("migration_users", keys)
        if mapping is None:
            user_id = insert(self.cursor, "codegang.users", identity)
            insert(self.cursor, table, {**keys, "user_id": user_id})
        else:
            user_id = mapping["user_id"]
        self.compare(table, keys, {"user_id": user_id})
        self.compare("codegang.users", {"user_id": user_id}, identity)
        return user_id

    def assignment(self, row, user_id):
        keys = {"assignment_id": row["id"]}
        mapping = self.mapping("migration_assignments", keys)
        snapshot = json.loads(row["snapshot_json"])
        if snapshot.get("form") != "function" or snapshot.get("level") not in ("중급", "INTERMEDIATE"):
            raise ImportFailure("Unexpected exercise type or level in a frozen assignment.")
        problem = snapshot["problem"]
        stamp = row["created_at"].replace(microsecond=0)
        project = {"source": "AI", "created_for": user_id, "title": problem["title"],
                   "topic": problem["concept"], "level": "INTERMEDIATE", "overview": problem["story"],
                   "full_code": snapshot["solution"], "prompt_input": snapshot, "status": "READY",
                   "created_at": stamp}
        project_id = mapping["project_id"] if mapping else insert(self.cursor, "codegang.projects", project)
        self.compare("codegang.projects", {"project_id": project_id}, project)
        step = {"project_id": project_id, "step_no": 1, "title": problem["title"],
                "explanation": problem["story"], "code": snapshot["starter_code"]}
        step_id = mapping["step_id"] if mapping else insert(self.cursor, "codegang.project_steps", step)
        self.compare("codegang.project_steps", {"step_id": step_id}, step)
        # Archived or legacy-only concept names are still retained verbatim in topic and prompt_input.
        concept = rows(self.cursor, "SELECT concept_id FROM codegang.concepts WHERE BINARY name=BINARY %s",
                       (problem["concept"],))
        concept_id = concept[0]["concept_id"] if concept else None
        fields = {"project_id": project_id, "step_id": step_id, "concept_id": concept_id, **function_problem(snapshot)}
        problem_id = mapping["problem_id"] if mapping else insert(self.cursor, "codegang.problems", fields)
        self.compare("codegang.problems", {"problem_id": problem_id}, fields)
        if concept_id is not None:
            concept_keys = {"project_id": project_id, "concept_id": concept_id}
            if not mapping:
                insert(self.cursor, "codegang.project_concepts", concept_keys)
            self.compare("codegang.project_concepts", concept_keys, {"is_weak_target": 0})
        begun = {"user_id": user_id, "project_id": project_id}
        completed = row["latest_completed"]
        progress = {"status": "COMPLETED" if completed else "IN_PROGRESS", "started_at": stamp, "current_step": 1,
                    "completed_at": completed.replace(microsecond=0) if completed else None}
        bridge_row = {"legacy_user_id": row["user_id"], "project_id": project_id, "problem_id": problem_id,
                      "step_id": step_id, "latest_code_hash": row["latest_code_hash"], "created_at": row["created_at"]}
        if not mapping:
            insert(self.cursor, "codegang.user_projects", {**begun, **progress})
            insert(self.cursor, BRIDGE + ".migration_assignments", {**keys, **bridge_row})
        self.compare("codegang.user_projects", begun, progress)
        self.compare(BRIDGE + ".migration_assignments", keys, bridge_row)
        return problem_id

    def submission(self, row, user_id, problem_id):
        keys = {"assignment_id": row["assignment_id"], "code_hash": row["code_hash"]}
        mapping = self.mapping("migration_submissions", keys)
        grade = json.loads(row["grade_json"]) if row["grade_json"] is not None else None
        fields = {"user_id": user_id, "problem_id": problem_id, **attempt_fields(
            row["code"], row["code_hash"], grade, row["created_at"], row["completed_at"], row["grading_token"])}
        attempt_id = mapping["attempt_id"] if mapping else insert(self.cursor, "codegang.problem_attempts", fields)
        self.compare("codegang.problem_attempts", {"attempt_id": attempt_id}, fields)
        bridge_row = {k: row[k] for k in ("created_at", "completed_at", "grading_token", "lease_until")}
        bridge_row["attempt_id"] = attempt_id
        if not mapping:
            insert(self.cursor, BRIDGE + ".migration_submissions", {**keys, **bridge_row})
        self.compare(BRIDGE + ".migration_submissions", keys, bridge_row)


def count(cursor, table, condition=""):
    cursor.execute(f"SELECT COUNT(*) AS n FROM {table} {condition}")
    return cursor.fetchone()["n"]


def compare_restore(cursor, apply):
    comparison = Comparison(cursor, apply)
    users = {}
    assignments = rows(cursor, """
        SELECT a.id,a.user_id,a.created_at,a.latest_code_hash,a.snapshot_json,
               s.code_hash AS latest_match,s.completed_at AS latest_completed
          FROM codekkang.coursework_assignments a
          LEFT JOIN codekkang.coursework_submissions s ON s.assignment_id=a.id AND s.code_hash=a.latest_code_hash
         WHERE a.snapshot_json IS NOT NULL ORDER BY a.user_id,a.created_at,a.id""")
    submitted = graded = evidence_count = failed_tests = 0
    for row in assignments:
        if row["latest_code_hash"] != row["latest_match"]:
            raise ImportFailure("Latest submission pointer has no matching stored answer.")
        legacy_id = row["user_id"]
        if legacy_id not in users:
            users[legacy_id] = comparison.user(legacy_id)
        user_id = users[legacy_id]
        problem_id = comparison.assignment(row, user_id)
        for submission in rows(cursor, """SELECT assignment_id,code_hash,code,created_at,completed_at,
                    grading_token,lease_until,grade_json FROM codekkang.coursework_submissions
                    WHERE assignment_id=%s ORDER BY code_hash""", (row["id"],)):
            comparison.submission(submission, user_id, problem_id)
            submitted += 1
            if submission["grade_json"] is not None:
                graded += 1
                run_result = json.loads(submission["grade_json"]).get("run_result")
                if run_result is not None:
                    evidence_count += 1
                    failed_tests += len(run_result.get("failures", run_result.get("failed", [])))
    reservations = rows(cursor, """SELECT id AS assignment_id,user_id AS legacy_user_id,
                              created_at,generation_token,lease_until,latest_code_hash
                         FROM codekkang.coursework_assignments WHERE snapshot_json IS NULL
                         ORDER BY user_id,created_at,id""")
    for reservation in reservations:
        legacy_id = reservation["legacy_user_id"]
        if legacy_id not in users:
            users[legacy_id] = comparison.user(legacy_id)
        keys = {"assignment_id": reservation["assignment_id"]}
        if comparison.mapping("migration_reservations", keys) is None:
            insert(cursor, BRIDGE + ".migration_reservations", reservation)
        comparison.compare(BRIDGE + ".migration_reservations", keys, reservation)
    expected_counts = {"migration_users": len(users), "migration_assignments": len(assignments),
                       "migration_submissions": submitted, "migration_reservations": len(reservations)}
    for table, expected in expected_counts.items():
        if count(cursor, f"{BRIDGE}.{table}") != expected:
            raise ImportFailure(f"Unmatched rows in {table}.")
    if count(cursor, "codekkang.coursework_submissions") != submitted:
        raise ImportFailure("Submissions exist outside the issued assignment set.")
    # Detect extra, unmapped rows even when every mapping still points to a valid original.
    for target, column, mapping, mapped_column, expected in (
        ("projects", "created_for", "migration_users", "user_id", len(assignments)),
        ("user_projects", "project_id", "migration_assignments", "project_id", len(assignments)),
        ("project_steps", "project_id", "migration_assignments", "project_id", len(assignments)),
        ("problems", "project_id", "migration_assignments", "project_id", len(assignments)),
        ("problem_attempts", "problem_id", "migration_assignments", "problem_id", submitted),
    ):
        if count(cursor, "codegang." + target, f"WHERE {column} IN (SELECT {mapped_column} FROM {BRIDGE}.{mapping})") != expected:
            raise ImportFailure(f"Unexpected target row count in {target}.")
    return {"users": len(users), "issued_assignments": len(assignments), "submissions": submitted,
            "unissued_reservations": len(reservations),
            "graded": graded, "ungraded": submitted - graded, "stored_test_results": evidence_count,
            "failed_tests": failed_tests,
            "source_projection_sha256": comparison.source.hexdigest(), "target_sha256": comparison.target.hexdigest()}


def run(command):
    token = os.getenv("COURSEWORK_REHEARSAL_TOKEN", "")
    host, socket = os.getenv("DESIGN_DB_HOST"), os.getenv("DESIGN_DB_SOCKET")
    if not re.fullmatch("[a-zA-Z0-9_-]{32,64}", token) or not (host or socket):
        raise ImportFailure("Supply the explicit rehearsal endpoint and its fresh isolation token.")
    with closing(pymysql.connect(host=host or "localhost", port=int(os.getenv("DESIGN_DB_PORT", "3306")),
                                 user=os.getenv("DESIGN_DB_ADMIN_USER", "root"), unix_socket=socket or None,
                                 password=os.getenv("DESIGN_DB_ADMIN_PASSWORD", ""), charset="utf8mb4",
                                 autocommit=True, cursorclass=DictCursor, connect_timeout=8)) as db, db.cursor() as cursor:
        marker = rows(cursor, f"SELECT token FROM {BRIDGE}.isolation_marker")
        if len(marker) != 1 or marker[0]["token"] != token:
            raise ImportFailure("The isolated server marker does not match.")
        lock = rows(cursor, "SELECT GET_LOCK('ccleccle.coursework.rehearsal',30) AS acquired")
        if lock[0]["acquired"] != 1:
            raise ImportFailure("Another coursework rehearsal holds the import lock.")
        db.select_db(BRIDGE)
        if command == "apply":
            for name, definition in BRIDGE_TABLES.items():
                cursor.execute(f"CREATE TABLE IF NOT EXISTS {name} ({definition}) ENGINE=InnoDB")
        cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
        cursor.execute("START TRANSACTION WITH CONSISTENT SNAPSHOT")
        result = compare_restore(cursor, command == "apply")
        db.commit()
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["apply", "verify"])
    try:
        report = run(parser.parse_args().command)
    except ImportFailure as error:
        sys.exit(str(error))
    except pymysql.MySQLError as error:
        code = error.args[0] if error.args and isinstance(error.args[0], int) else "unknown"
        sys.exit(f"Coursework rehearsal database operation failed (error {code}).")
    except (KeyError, ValueError, TypeError, AttributeError):
        sys.exit("A frozen source row or environment setting has an unsupported format.")
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    main()
