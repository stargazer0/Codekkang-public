"""Migrate a restored or live Studio shelf on the selected MariaDB socket.

Run python -m backend.migrations.studio_live {apply,verify}. The live coursework
bridge must already be installed. Drain Studio writes before switching app modes.
Schema creation is restartable. The data backfill and its audit commit together.
"""

import argparse
from contextlib import closing
from datetime import datetime
from hashlib import sha256
import json
import os
import sys

import pymysql

from backend.app.database import DatabaseUnavailable
from backend.migrations.coursework_import import ImportFailure, canonical
from backend.migrations.coursework_live import check_mapping_tables


BRIDGE = "studio_design_projects"
KEYS = {BRIDGE: ("studio_id", {"project_id"})}
FOREIGN_KEYS = {BRIDGE: {("studio_id", "codekkang.studio_projects", "id"),
                         ("project_id", "codegang.projects", "project_id")}}


def bootstrap(cur):
    cur.execute("SELECT COUNT(*) FROM mysql.user WHERE User='codekkang_app' AND Host='%'")
    if cur.fetchone() != (1,):
        raise ImportFailure("The existing codekkang_app runtime account was not found.")
    cur.execute("""CREATE TABLE IF NOT EXISTS codekkang.studio_design_projects (
        studio_id CHAR(36) CHARACTER SET ascii COLLATE ascii_bin NOT NULL PRIMARY KEY,
        project_id BIGINT UNSIGNED NOT NULL UNIQUE,
        FOREIGN KEY (studio_id) REFERENCES codekkang.studio_projects(id),
        FOREIGN KEY (project_id) REFERENCES codegang.projects(project_id)
    ) ENGINE=InnoDB""")
    check_mapping_tables(cur, KEYS, FOREIGN_KEYS)
    # Other read/insert rights on these v1.2 tables come from coursework_live.
    cur.execute("GRANT SELECT, INSERT ON codekkang.studio_design_projects TO 'codekkang_app'@'%'")
    cur.execute("GRANT UPDATE (prompt_input) ON codegang.projects TO 'codekkang_app'@'%'")
    cur.execute("GRANT UPDATE (current_step,status,completed_at) ON codegang.user_projects TO 'codekkang_app'@'%'")


def backfill(cur):
    from backend.app.studio_store import sync_project

    cur.execute("""SELECT u.id FROM codekkang.users u
        WHERE EXISTS (SELECT 1 FROM codekkang.studio_projects s WHERE s.user_id=u.id)
        ORDER BY u.id FOR UPDATE""")
    cur.fetchall()
    cur.execute("SELECT user_id,id FROM codekkang.studio_projects ORDER BY user_id,id FOR UPDATE")
    for owner, public_id in cur.fetchall():
        sync_project(cur, owner, public_id)


def project_projection(row):
    key, interest, status, snapshot, progress, output = row
    return [key, interest, status, json.loads(snapshot), json.loads(progress),
            json.loads(output) if output is not None else None]


def verify_structure(cur, owner, key, projection):
    _, interest, status, snapshot, progress, _ = projection
    cur.execute("""SELECT p.project_id,p.created_for,p.source,p.status,p.topic,p.title,p.overview,
                          p.created_at,p.prompt_input,u.user_id,i.email,i.nickname,i.status,i.role,i.password_hash,p.level
                   FROM codekkang.studio_design_projects m
                   JOIN codegang.projects p ON p.project_id=m.project_id
                   JOIN codekkang.cw_design_users u ON u.legacy_user_id=%s
                   JOIN codegang.users i ON i.user_id=u.user_id
                   WHERE m.studio_id=%s""", (owner, key))
    row = cur.fetchone()
    if row is None:
        raise ImportFailure("Missing Studio project or identity mapping.")
    project_id, assigned_owner, source, state, topic, title, overview, created, raw_meta, mapped_owner = row[:10]
    if row[10:15] != (f"legacy-{owner}@coursework.invalid", f"legacy-{owner}", "SUSPENDED", "LEARNER", None):
        raise ImportFailure("Studio identity differs from its reserved, passwordless learner mapping.")
    if (assigned_owner, source, state, topic, title, overview) != (
            mapped_owner, "AI", "READY", interest, snapshot["title"], snapshot["summary"]):
        raise ImportFailure("Studio content or project ownership differs.")
    meta = json.loads(raw_meta)["studio"]
    timestamp = datetime.fromisoformat(meta["createdAt"])
    if meta["id"] != key or not isinstance(meta["saved"], (bool, int)) or meta["saved"] not in (0, 1):
        raise ImportFailure("Invalid Studio shelf metadata.")
    if created != timestamp.replace(microsecond=0):
        raise ImportFailure("Studio creation time differs.")
    level = row[15]
    if meta["levelSource"] == "placementAtCreation":
        cur.execute("""SELECT COUNT(*) FROM codekkang.level_check_attempts
                       WHERE user_id=%s AND passed=total AND submitted_at<=%s""", (owner, timestamp))
        qualified, = cur.fetchone()
        if level != ("INTERMEDIATE" if qualified else "BEGINNER"):
            raise ImportFailure("Migrated Studio level disagrees with the learner's historical assessment.")
    elif meta["levelSource"] != "generation" or level not in ("INTERMEDIATE", "BEGINNER"):
        raise ImportFailure("Unknown Studio generation level or provenance.")
    cur.execute("""SELECT t.step_no,t.title,t.explanation,t.code,q.project_id,q.question,q.code_template,
                          q.problem_type,q.function_signature
                   FROM codegang.project_steps t LEFT JOIN codegang.problems q ON q.step_id=t.step_id
                   WHERE t.project_id=%s ORDER BY t.step_no""", (project_id,))
    expected_steps = [(number, step["title"], step["instructions"], step["starterCode"],
                       project_id, step["instructions"], step["starterCode"], "FUNCTION_WRITE",
                       step["starterCode"].splitlines()[0])
                      for number, step in enumerate(snapshot["steps"], 1)]
    if list(cur.fetchall()) != expected_steps:
        raise ImportFailure("Studio normalized steps and problems differ.")
    cur.execute("SELECT COUNT(*) FROM codegang.problems WHERE project_id=%s", (project_id,))
    if cur.fetchone() != (len(expected_steps),):
        raise ImportFailure("Unexpected extra Studio problems.")
    cur.execute("""SELECT user_id,status,current_step,completed_at FROM codegang.user_projects
                   WHERE project_id=%s ORDER BY user_id""", (project_id,))
    enrollments = list(cur.fetchall())
    started = status in ("active", "completed")
    if len(enrollments) != int(started):
        raise ImportFailure("Studio start state and number of enrollments differ.")
    passed = sum(item["passed"] for item in progress)
    if started:
        actual_owner, actual_status, current, completed = enrollments[0]
        expected = ("COMPLETED" if status == "completed" else "IN_PROGRESS",
                    min(passed + 1, len(expected_steps)))
        if (actual_status, current) != expected or actual_owner != mapped_owner or (
                (completed is not None) != (status == "completed")):
            raise ImportFailure("Studio learner enrollment or resume step differs.")
    cur.execute("""SELECT a.user_id,a.status,a.score,a.verdict,a.submitted_answer,a.answer_hash,a.test_result
                   FROM codegang.problem_attempts a JOIN codegang.problems p ON a.problem_id=p.problem_id
                   WHERE p.project_id=%s""", (project_id,))
    for attempt_owner, state, score, verdict, code, digest, result in cur.fetchall():
        passed = score == 100
        normalized = "\n".join(line.rstrip() for line in code.splitlines()).strip()
        if (attempt_owner != mapped_owner or state != "GRADED" or score not in (0, 100) or
                verdict != ("CORRECT" if passed else "WRONG") or
                sha256(normalized.encode()).hexdigest() != digest or
                canonical(json.loads(result)) != canonical({"passed": passed})):
            raise ImportFailure("Invalid Studio learner attempt, answer hash or grade.")
    return [meta["requestId"], meta["position"], timestamp]


def verify(cur):
    from backend.app.studio_store import read_project

    source_hash, target_hash = sha256(), sha256()
    counts = dict(projects=0, candidate=0, saved=0, active=0, completed=0, steps=0,
                  current_step_answers=0, passed_steps=0)
    owners = set()
    cur.execute("""SELECT user_id,id,interest,status,snapshot_json,progress_json,final_output_json,
                          request_id,position_no,created_at
                   FROM codekkang.studio_projects ORDER BY user_id,id""")
    for owner, *source_row in cur.fetchall():
        public_id = source_row[0]
        source = project_projection(source_row[:6])
        actual = read_project(cur, owner, public_id)
        if actual is None:
            raise ImportFailure("A Studio project has no learner-owned v1.2 record.")
        target = project_projection(actual)
        if canonical(source) != canonical(target):
            raise ImportFailure(f"Stored Studio project differs from its legacy state: {public_id}.")
        source_shelf = source_row[6:]
        target_shelf = verify_structure(cur, owner, public_id, source)
        if canonical(source_shelf) != canonical(target_shelf):
            raise ImportFailure(f"Studio batch, position or creation time changed: {public_id}.")
        for digest, value, shelf in ((source_hash, source, source_shelf), (target_hash, target, target_shelf)):
            digest.update((canonical([owner, value, shelf]) + "\n").encode())
        _, _, status, snapshot, progress, _ = source
        counts["projects"] += 1
        counts[status] += 1
        counts["steps"] += len(snapshot["steps"])
        counts["current_step_answers"] += len(progress)
        counts["passed_steps"] += sum(1 for attempt in progress if attempt["passed"])
        owners.add(owner)
    cur.execute("SELECT COUNT(*) FROM codekkang.studio_design_projects")
    if cur.fetchone() != (counts["projects"],):
        raise ImportFailure("Unexpected extra or missing Studio mapping.")
    cur.execute("""SELECT COUNT(*) FROM codekkang.studio_design_projects s
        JOIN codekkang.cw_design_assignments c ON c.project_id=s.project_id""")
    if cur.fetchone() != (0,):
        raise ImportFailure("A Studio project overlaps a department coding assignment.")
    return {**counts, "users": len(owners), "source_projection_sha256": source_hash.hexdigest(),
            "target_sha256": target_hash.hexdigest()}


def run(command):
    socket = os.environ.get("DESIGN_DB_SOCKET")
    if not socket or not os.path.isabs(socket):
        raise ImportFailure("Set an absolute DESIGN_DB_SOCKET for the intended MariaDB server.")
    with closing(pymysql.connect(unix_socket=socket, user=os.getenv("DESIGN_DB_ADMIN_USER", "root"),
                                 password=os.environ["DESIGN_DB_ADMIN_PASSWORD"], database="codekkang",
                                 charset="utf8mb4", autocommit=True, connect_timeout=8)) as db, db.cursor() as cur:
        cur.execute("SELECT GET_LOCK('ccleccle.studio.live',30),@@foreign_key_checks,@@unique_checks,@@check_constraint_checks")
        if cur.fetchone() != (1, 1, 1, 1):
            raise ImportFailure("Migration lock or database integrity checks unavailable.")
        cur.execute("SELECT function_signature,tests FROM codegang.problems LIMIT 0")
        cur.execute("SELECT test_result FROM codegang.problem_attempts LIMIT 0")
        check_mapping_tables(cur)
        if command == "apply":
            bootstrap(cur)
        else:
            check_mapping_tables(cur, KEYS, FOREIGN_KEYS)
        cur.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
        cur.execute("START TRANSACTION" if command == "apply" else "START TRANSACTION READ ONLY")
        try:
            if command == "apply":
                backfill(cur)
            report = verify(cur)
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
        sys.exit(f"Live Studio migration database error {number}.")
    except (KeyError, AttributeError, TypeError, ValueError):
        sys.exit("Required environment setting or Studio source field is missing or invalid.")
    print(json.dumps(summary, sort_keys=True))
