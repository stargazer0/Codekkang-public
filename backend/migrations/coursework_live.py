"""Bootstrap, backfill and audit live coursework across the two schemas on one MariaDB server.

Run python -m backend.migrations.coursework_live {apply,verify} with DESIGN_DB_SOCKET and
DESIGN_DB_ADMIN_PASSWORD. The application keeps its existing learner IDs, sessions, UUIDs
and job leases. Schema creation and GRANT are restartable DDL. Backfill and its audit share
one transaction. Stop coursework writes during the initial cutover.
"""

import argparse
from contextlib import closing
import json
import os
import re
import sys

import pymysql
from pymysql.cursors import DictCursor

from backend.app.database import DatabaseUnavailable
from backend.migrations.coursework_import import (
    Comparison, ImportFailure, attempt_fields, count, find, function_problem, rows,
)


TABLES = {
    "cw_design_users": """
        legacy_user_id BIGINT UNSIGNED NOT NULL PRIMARY KEY, user_id BIGINT UNSIGNED NOT NULL UNIQUE,
        FOREIGN KEY (legacy_user_id) REFERENCES codekkang.users(id),
        FOREIGN KEY (user_id) REFERENCES codegang.users(user_id)""",
    "cw_design_assignments": """
        assignment_id CHAR(36) CHARACTER SET ascii COLLATE ascii_bin NOT NULL PRIMARY KEY,
        project_id BIGINT UNSIGNED NOT NULL UNIQUE, problem_id BIGINT UNSIGNED NOT NULL UNIQUE,
        FOREIGN KEY (assignment_id) REFERENCES codekkang.coursework_assignments(id),
        FOREIGN KEY (project_id) REFERENCES codegang.projects(project_id),
        FOREIGN KEY (problem_id) REFERENCES codegang.problems(problem_id)""",
    "cw_design_submissions": """
        assignment_id CHAR(36) CHARACTER SET ascii COLLATE ascii_bin NOT NULL, code_hash BINARY(32) NOT NULL,
        attempt_id BIGINT UNSIGNED NOT NULL UNIQUE,
        PRIMARY KEY (assignment_id,code_hash),
        FOREIGN KEY (assignment_id,code_hash) REFERENCES codekkang.coursework_submissions(assignment_id,code_hash),
        FOREIGN KEY (assignment_id) REFERENCES codekkang.cw_design_assignments(assignment_id),
        FOREIGN KEY (attempt_id) REFERENCES codegang.problem_attempts(attempt_id)""",
}

KEYS = {
    "cw_design_users": ("legacy_user_id", {"user_id"}),
    "cw_design_assignments": ("assignment_id", {"project_id", "problem_id"}),
    "cw_design_submissions": ("assignment_id,code_hash", {"attempt_id"}),
}
FOREIGN_KEYS = {
    "cw_design_users": {("legacy_user_id", "codekkang.users", "id"), ("user_id", "codegang.users", "user_id")},
    "cw_design_assignments": {("assignment_id", "codekkang.coursework_assignments", "id"),
                              ("project_id", "codegang.projects", "project_id"), ("problem_id", "codegang.problems", "problem_id")},
    "cw_design_submissions": {("assignment_id,code_hash", "codekkang.coursework_submissions", "assignment_id,code_hash"),
                              ("assignment_id", "codekkang.cw_design_assignments", "assignment_id"),
                              ("attempt_id", "codegang.problem_attempts", "attempt_id")},
}


def check_unique_indexes(table, indexes, definitions=KEYS):
    primary, unique = definitions[table]
    keys = {(name == "PRIMARY", columns) for name, columns, nonunique in indexes if not nonunique}
    if keys != {(True, primary)} | {(False, field) for field in unique}:
        raise ImportFailure(f"Unexpected primary or unique keys on {table}.")


def check_columns(table, columns, definitions=KEYS):
    primary, unique = definitions[table]
    names = set(primary.split(",")) | unique
    if {name for name, *_ in columns} != names:
        raise ImportFailure(f"Unexpected mapping columns on {table}.")
    for name, column_type, collation, nullable in columns:
        expected = {"assignment_id": ("char(36)", "ascii_bin"), "studio_id": ("char(36)", "ascii_bin"),
                    "code_hash": ("binary(32)", None)}
        actual = (re.sub(r"^bigint\(\d+\)", "bigint", column_type), collation)
        if nullable != "NO" or actual != expected.get(name, ("bigint unsigned", None)):
            raise ImportFailure(f"Unexpected identity column type on {table}.")


def check_mapping_tables(cur, keys=KEYS, foreign_keys=FOREIGN_KEYS):
    for table in keys:
        params = (table,)
        cur.execute("""SELECT ENGINE FROM information_schema.TABLES
                       WHERE TABLE_SCHEMA='codekkang' AND TABLE_NAME=%s""", params)
        if cur.fetchone() != ("InnoDB",):
            raise ImportFailure(f"A transactional mapping table is required for {table}.")
        cur.execute("""SELECT COLUMN_NAME,COLUMN_TYPE,COLLATION_NAME,IS_NULLABLE FROM information_schema.COLUMNS
                       WHERE TABLE_SCHEMA='codekkang' AND TABLE_NAME=%s""", params)
        check_columns(table, cur.fetchall(), keys)
        cur.execute("""SELECT INDEX_NAME,GROUP_CONCAT(COLUMN_NAME ORDER BY SEQ_IN_INDEX),NON_UNIQUE
                       FROM information_schema.STATISTICS WHERE TABLE_SCHEMA='codekkang' AND TABLE_NAME=%s
                       GROUP BY INDEX_NAME,NON_UNIQUE HAVING COUNT(SUB_PART)=0""", params)
        check_unique_indexes(table, cur.fetchall(), keys)
        cur.execute("""SELECT GROUP_CONCAT(k.COLUMN_NAME ORDER BY k.ORDINAL_POSITION),
                              CONCAT(k.REFERENCED_TABLE_SCHEMA,'.',k.REFERENCED_TABLE_NAME),
                              GROUP_CONCAT(k.REFERENCED_COLUMN_NAME ORDER BY k.ORDINAL_POSITION)
                       FROM information_schema.KEY_COLUMN_USAGE k JOIN information_schema.REFERENTIAL_CONSTRAINTS r
                         ON r.CONSTRAINT_SCHEMA=k.CONSTRAINT_SCHEMA AND r.CONSTRAINT_NAME=k.CONSTRAINT_NAME AND r.TABLE_NAME=k.TABLE_NAME
                       WHERE k.TABLE_SCHEMA='codekkang' AND k.TABLE_NAME=%s
                         AND r.UPDATE_RULE IN ('RESTRICT','NO ACTION') AND r.DELETE_RULE IN ('RESTRICT','NO ACTION')
                       GROUP BY k.CONSTRAINT_NAME,k.REFERENCED_TABLE_SCHEMA,k.REFERENCED_TABLE_NAME""", params)
        if set(cur.fetchall()) != foreign_keys[table]:
            raise ImportFailure(f"Unexpected mapping ownership constraints on {table}.")


def bootstrap(cur):
    cur.execute("SELECT COUNT(*) FROM mysql.user WHERE User='codekkang_app' AND Host='%'")
    if cur.fetchone() != (1,):
        raise ImportFailure("The existing codekkang_app runtime account was not found.")
    for name, columns in TABLES.items():
        cur.execute(f"CREATE TABLE IF NOT EXISTS codekkang.{name} ({columns}) ENGINE=InnoDB")
    check_mapping_tables(cur)
    grants = {f"codekkang.{name}": "SELECT, INSERT" for name in TABLES}
    grants.update({
        "codegang.users": "SELECT (user_id,email,nickname,status,role), INSERT (email,nickname,status,role)",
        "codegang.concepts": "SELECT (concept_id,name)",
        "codegang.projects": "SELECT, INSERT",
        "codegang.project_steps": "SELECT, INSERT",
        "codegang.project_concepts": "SELECT, INSERT",
        "codegang.problems": "SELECT, INSERT",
        "codegang.user_projects": "SELECT, INSERT, UPDATE (status,completed_at)",
        "codegang.problem_attempts": "SELECT, INSERT, UPDATE (status,test_result,grading_detail,graded_at,score,verdict,feedback)",
    })
    for table, privileges in grants.items():
        cur.execute(f"GRANT {privileges} ON {table} TO 'codekkang_app'@'%'")


def expected_attempt(source, actual):
    grade = json.loads(source["grade_json"]) if source["grade_json"] is not None else None
    fields = attempt_fields(source["code"], source["code_hash"], grade, source["created_at"],
                            source["completed_at"], source["grading_token"])
    # During live grading the runner commits its evidence before making the AI call.
    if grade is None and actual["grading_detail"] is not None:
        detail = json.loads(actual["grading_detail"])
        if not isinstance(detail, dict) or set(detail) != {"run_result"}:
            raise ImportFailure("A nonfinal attempt contains completed grading fields.")
        evidence = detail["run_result"]
        failures = evidence.get("failures", evidence.get("failed"))
        if not isinstance(failures, list):
            raise ImportFailure("Pre-grading runner evidence is invalid.")
        fields.update(grading_detail=detail, test_result={
            "passed": evidence["passed"], "total": evidence["total"],
            "failed": [entry["test"] if isinstance(entry, dict) else entry for entry in failures], "error": evidence.get("error"),
        })
    return fields


def require_mapping(cur, table, keys):
    row = find(cur, table, keys)
    if row is None:
        raise ImportFailure(f"Missing correspondence in {table}.")
    return row


def verify_assignment(cur, comparison, assignment, owner, mapped):
    project = mapped["project_id"]
    problem = mapped["problem_id"]
    doc = json.loads(assignment["snapshot_json"])
    if doc["form"] != "function" or doc["level"] not in ("중급", "INTERMEDIATE"):
        raise ImportFailure("Unsupported published assignment format.")
    question = doc["problem"]
    created = assignment["created_at"].replace(microsecond=0)
    comparison.compare("codegang.projects", {"project_id": project}, {
        "source": "AI", "created_for": owner, "title": question["title"], "topic": question["concept"],
        "level": "INTERMEDIATE", "overview": question["story"], "full_code": doc["solution"],
        "prompt_input": doc, "status": "READY", "created_at": created,
    })
    problem_row = require_mapping(cur, "codegang.problems", {"problem_id": problem})
    step = problem_row["step_id"]
    comparison.compare("codegang.project_steps", {"step_id": step}, {
        "project_id": project, "step_no": 1, "title": question["title"],
        "explanation": question["story"], "code": doc["starter_code"],
    })
    comparison.compare("codegang.problems", {"problem_id": problem}, {
        "project_id": project, "step_id": step, **function_problem(doc),
    })
    cur.execute("SELECT concept_id,is_weak_target FROM codegang.project_concepts WHERE project_id=%s", (project,))
    concepts = cur.fetchall()
    linked = problem_row["concept_id"]
    if list(concepts) != ([{"concept_id": linked, "is_weak_target": 0}] if linked is not None else []):
        raise ImportFailure("Project and problem concept links disagree.")
    if linked is not None:
        comparison.compare("codegang.concepts", {"concept_id": linked}, {"name": question["concept"]})
    completed = assignment["latest_completed"]
    comparison.compare("codegang.user_projects", {"project_id": project, "user_id": owner}, {
        "status": "COMPLETED" if completed else "IN_PROGRESS", "current_step": 1, "started_at": created,
        "completed_at": completed.replace(microsecond=0) if completed else None,
    })


def verify(cur):
    comparison = Comparison(cur, False)
    counts = dict(users=0, issued_assignments=0, unissued_reservations=0, submissions=0, graded=0, stored_test_results=0)
    owners = {}
    assignments = rows(cur, """
        SELECT a.*,s.code_hash AS latest_match,s.completed_at AS latest_completed
        FROM codekkang.coursework_assignments a LEFT JOIN codekkang.coursework_submissions s
          ON s.assignment_id=a.id AND s.code_hash=a.latest_code_hash ORDER BY a.user_id,a.id
    """)
    for assignment in assignments:
        legacy = assignment["user_id"]
        if legacy not in owners:
            mapping = require_mapping(cur, "codekkang.cw_design_users", {"legacy_user_id": legacy})
            owners[legacy] = mapping["user_id"]
            comparison.compare("codegang.users", {"user_id": owners[legacy]}, {
                "email": f"legacy-{legacy}@coursework.invalid", "nickname": f"legacy-{legacy}",
                "status": "SUSPENDED", "role": "LEARNER", "password_hash": None,
            })
        if assignment["latest_code_hash"] != assignment["latest_match"]:
            raise ImportFailure("A latest submission pointer has no matching source row.")
        if assignment["snapshot_json"] is None:
            counts["unissued_reservations"] += 1
            if assignment["latest_code_hash"] is not None:
                raise ImportFailure("An unissued assignment contains a submission pointer.")
            continue
        counts["issued_assignments"] += 1
        mapped = require_mapping(cur, "codekkang.cw_design_assignments", {"assignment_id": assignment["id"]})
        verify_assignment(cur, comparison, assignment, owners[legacy], mapped)
        submissions = rows(cur, """SELECT * FROM codekkang.coursework_submissions
                                    WHERE assignment_id=%s ORDER BY code_hash""", (assignment["id"],))
        for source in submissions:
            keys = {"assignment_id": assignment["id"], "code_hash": source["code_hash"]}
            attempt = require_mapping(cur, "codekkang.cw_design_submissions", keys)["attempt_id"]
            actual = require_mapping(cur, "codegang.problem_attempts", {"attempt_id": attempt})
            fields = expected_attempt(source, actual)
            comparison.compare("codegang.problem_attempts", {"attempt_id": attempt},
                               {"user_id": owners[legacy], "problem_id": mapped["problem_id"], **fields})
            counts["submissions"] += 1
            counts["graded"] += int(source["grade_json"] is not None)
            counts["stored_test_results"] += int(fields["test_result"] is not None)
    counts["users"] = len(owners)
    # The identity map and private AI projects are now shared with Studio. The
    # owner loop above checks each coursework owner; audit only coursework roots here.
    for table, key in (("cw_design_assignments", "issued_assignments"),
                       ("cw_design_submissions", "submissions"), ("coursework_submissions", "submissions")):
        if count(cur, "codekkang." + table) != counts[key]:
            raise ImportFailure(f"Missing or extra source mappings in {table}.")
    for table, column, source, key, name in (
        ("projects", "project_id", "assignments", "project_id", "issued_assignments"),
        ("problems", "project_id", "assignments", "project_id", "issued_assignments"),
        ("project_steps", "project_id", "assignments", "project_id", "issued_assignments"),
        ("user_projects", "project_id", "assignments", "project_id", "issued_assignments"),
        ("problem_attempts", "problem_id", "assignments", "problem_id", "submissions"),
    ):
        condition = f"WHERE {column} IN (SELECT {key} FROM codekkang.cw_design_{source})"
        if count(cur, "codegang." + table, condition) != counts[name]:
            raise ImportFailure(f"Missing or extra v1.2 records in {table}.")
    source_digest, target_digest = comparison.source.hexdigest(), comparison.target.hexdigest()
    if source_digest != target_digest:
        raise ImportFailure("Canonical source and target values have different checksums.")
    return {**counts, "source_projection_sha256": source_digest, "target_sha256": target_digest}


def backfill(cur):
    from backend.app.coursework_store import sync_assignment, sync_submission

    # Lock in the same owner -> assignment -> submission order as the web
    # routes. New assignments/submissions wait on the indexed ranges until commit.
    cur.execute("""SELECT u.id FROM codekkang.users u
                   WHERE EXISTS (SELECT 1 FROM codekkang.coursework_assignments a WHERE a.user_id=u.id)
                   ORDER BY u.id FOR UPDATE""")
    cur.fetchall()
    cur.execute("SELECT user_id,id FROM codekkang.coursework_assignments ORDER BY user_id,id FOR UPDATE")
    assignments = cur.fetchall()
    for owner, key in assignments:
        sync_assignment(cur, owner, key)
        cur.execute("""SELECT code_hash FROM codekkang.coursework_submissions
                       WHERE assignment_id=%s ORDER BY code_hash FOR UPDATE""", (key,))
        for (code_hash,) in cur.fetchall():
            sync_submission(cur, owner, key, code_hash)


def run(command):
    socket = os.environ.get("DESIGN_DB_SOCKET")
    if not socket or not os.path.isabs(socket):
        raise ImportFailure("Set an absolute DESIGN_DB_SOCKET for the intended MariaDB server.")
    with closing(pymysql.connect(unix_socket=socket, user=os.getenv("DESIGN_DB_ADMIN_USER", "root"),
                                 password=os.environ["DESIGN_DB_ADMIN_PASSWORD"], database="codekkang",
                                 charset="utf8mb4", autocommit=True, connect_timeout=8)) as db, db.cursor() as cur:
        cur.execute("SELECT GET_LOCK('ccleccle.coursework.live',30),@@foreign_key_checks,@@unique_checks,@@check_constraint_checks")
        if cur.fetchone() != (1, 1, 1, 1):
            raise ImportFailure("Migration lock or integrity checks unavailable.")
        cur.execute("SELECT function_signature,blank_line,tests FROM codegang.problems LIMIT 0")
        cur.execute("SELECT test_result FROM codegang.problem_attempts LIMIT 0")
        if command == "apply":
            bootstrap(cur)
        else:
            check_mapping_tables(cur)
        cur.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
        db.begin()
        try:
            if command == "apply":
                backfill(cur)
            with db.cursor(DictCursor) as audit:
                report = verify(audit)
            db.commit()
        except BaseException:
            db.rollback()
            raise
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("apply", "verify"))
    try:
        summary = run(parser.parse_args().command)
    except (ImportFailure, DatabaseUnavailable) as exc:
        sys.exit(str(exc))
    except pymysql.MySQLError as exc:
        number = exc.args[0] if exc.args and isinstance(exc.args[0], int) else "unknown"
        sys.exit(f"Live coursework migration database error {number}.")
    except (KeyError, AttributeError, TypeError, ValueError):
        sys.exit("Required environment setting or coursework source field is missing or invalid.")
    print(json.dumps(summary, sort_keys=True))
