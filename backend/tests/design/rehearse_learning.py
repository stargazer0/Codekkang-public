"""Compare the restored learner experience before and after the v1.2 coursework switch.

Run inside the isolated app container (loopback HTTP, cloned MariaDB Unix socket):
    python -m backend.tests.design.rehearse_learning before /tmp/learning-baseline.json
    python -m backend.tests.design.rehearse_learning after /tmp/learning-baseline.json

The three REHEARSAL_{PROJECT,STUDIO,COURSEWORK}_USER variables name existing QA
accounts. The baseline contains identifiers, aggregate counts and digests only.
"""

import argparse
from contextlib import ExitStack, closing, contextmanager
from hashlib import sha256
from hmac import compare_digest
from http.client import HTTPConnection
from http.cookies import SimpleCookie
import json
import os
from pathlib import Path
import re
import secrets
from urllib.parse import quote

import pymysql

from backend.app.passwords import hash_password


QA_USERS = {"studio_ui_4fed6ced", "cw_ui_2b15e9a28f24"}


def check(condition, message):
    if not condition:
        raise RuntimeError(message)


def digest(value):
    encoded = json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return sha256(encoded.encode("utf-8")).hexdigest()


class LocalApp:
    def __init__(self):
        self.cookie = ""
        self.coursework_source = None

    def request(self, method, path, payload=None, status=200):
        headers = {"Cookie": self.cookie, "X-Codekkang-Request": "1", "Content-Type": "application/json"}
        with closing(HTTPConnection("127.0.0.1", 8000, timeout=10)) as http:
            http.request(method, path, json.dumps(payload) if payload is not None else None, headers)
            response = http.getresponse()
            check(response.status == status, f"{method} {path} returned {response.status}, expected {status}")
            if value := response.getheader("Set-Cookie"):
                self.cookie = "; ".join(f"{k}={v.value}" for k, v in SimpleCookie(value).items())
            self.coursework_source = response.getheader("X-Coursework-Source")
            body = response.read()
        return json.loads(body) if body else None

    def login(self, name, password):
        result = self.request("POST", "/api/auth/login", {"username": name, "password": password})
        check(result["username"] == name and self.cookie, "Login returned the wrong learner")
        check(self.request("GET", "/api/auth/me") == result, "Session owner mismatch")

    def logout(self):
        former = LocalApp()
        former.cookie = self.cookie
        self.request("POST", "/api/auth/logout", {}, status=204)
        former.request("GET", "/api/auth/me", status=401)


def isolated_db():
    token = os.environ["COURSEWORK_REHEARSAL_TOKEN"]
    check(re.fullmatch(r"[0-9a-fA-F]{64}", token), "Missing rehearsal token")
    check(os.environ["DESIGN_DB_SOCKET"] == "/run/mysqld/mysqld.sock", "A local rehearsal socket is required")
    check(not any(os.getenv(key) for key in ("COURSEWORK_AI_ENDPOINT", "COURSEWORK_AI_UDS", "AI_BASE_URL")),
          "External AI must be disconnected for replay")
    db = pymysql.connect(unix_socket=os.environ["DESIGN_DB_SOCKET"], database="codekkang",
                         user=os.getenv("DESIGN_DB_ADMIN_USER", "root"), password=os.environ["DESIGN_DB_ADMIN_PASSWORD"],
                         charset="utf8mb4", connect_timeout=5, autocommit=True)
    try:
        with db.cursor() as cur:
            cur.execute("SELECT token FROM coursework_rehearsal.isolation_marker")
            rows = cur.fetchall()
            check(len(rows) == 1 and compare_digest(rows[0][0], token), "Isolated clone marker mismatch")
        return db
    except BaseException:
        db.close()
        raise


@contextmanager
def qa_credentials(cur, name):
    check(name in QA_USERS, "Temporary credentials are limited to the approved clone QA learners")
    cur.execute("SELECT id,password_hash FROM users WHERE BINARY username=%s", (name,))
    row = cur.fetchone()
    check(row is not None, "An explicitly selected QA learner is missing from the clone")
    owner, original = row
    password = secrets.token_urlsafe(32)
    temporary = hash_password(password)
    cur.execute("UPDATE users SET password_hash=%s WHERE id=%s AND password_hash=%s", (temporary, owner, original))
    check(cur.rowcount == 1, "QA learner changed while setting temporary credentials")
    try:
        yield owner, password
    finally:
        cur.execute("UPDATE users SET password_hash=%s WHERE id=%s AND password_hash=%s", (original, owner, temporary))
        check(cur.rowcount == 1, "Cannot restore the QA learner's original password hash")


def project_state(app, cur, owner):
    cur.execute("""
        SELECT a.project_slug,a.version,COALESCE(JSON_LENGTH(c.document,'$.steps'),1)
        FROM assignments a LEFT JOIN course_projects c ON c.slug=a.project_slug AND c.version=a.version
        WHERE a.user_id=%s
    """, (owner,))
    row = cur.fetchone()
    check(row is not None, "The selected project learner has no active assignment")
    slug, version, total = row
    cur.execute("SELECT COUNT(*) FROM step_progress WHERE user_id=%s AND project_slug=%s AND version=%s AND score=100",
                (owner, slug, version))
    completed = cur.fetchone()[0]
    actual = app.request("GET", "/api/projects/" + quote(slug, safe=""))
    progress = {"completed": completed, "total": total, "score": 100 * completed // total}
    check(actual["slug"] == slug and actual["version"] == version and actual["progress"] == progress,
          "The learner's project, version or progress differs from the restored assignment")
    return {"slug": slug, "version": version, **progress}


def studio_state(app, cur, owner, prepare):
    shelf = app.request("GET", "/api/studio")["projects"]
    saved = [project for project in shelf if project["status"] == "saved"]
    if not saved and prepare:
        candidate = next((p for p in shelf if p["status"] == "candidate"), None)
        check(candidate is not None, "Missing both a saved Studio project and a visible QA candidate")
        app.request("POST", f"/api/studio/{candidate['id']}/save", {})
        print("Prepared the saved-state control by saving an existing QA candidate on the clone.")
        shelf = app.request("GET", "/api/studio")["projects"]
        saved = [project for project in shelf if project["status"] == "saved"]
    check(saved, "Studio did not restore a saved project")
    cur.execute("""
        SELECT id,status,SHA2(snapshot_json,256),SHA2(progress_json,256),SHA2(final_output_json,256)
        FROM studio_projects WHERE user_id=%s ORDER BY id
    """, (owner,))
    all_projects = cur.fetchall()
    states = {row[0]: row[1] for row in all_projects}
    check(all(states.get(p["id"]) == p["status"] for p in shelf), "Studio shelf contains a mismatched owner or status")
    check({p["id"] for p in shelf if p["status"] != "candidate"} ==
          {key for key, state in states.items() if state != "candidate"}, "Studio shelf lost a saved or started project")
    return {"saved": len(saved), "active": sum(p["status"] == "active" for p in shelf),
            "completed": sum(p["status"] == "completed" for p in shelf),
            "shelf_sha256": digest(shelf), "db_sha256": digest(all_projects)}


def source_submission(cur, owner):
    cur.execute("""
        SELECT a.id,s.code_hash,s.code,s.grade_json,
               (SELECT COUNT(*) FROM coursework_submissions x WHERE x.assignment_id=a.id)
        FROM coursework_assignments a JOIN coursework_submissions s
          ON s.assignment_id=a.id AND s.code_hash=a.latest_code_hash
        WHERE a.user_id=%s AND s.grade_json IS NOT NULL
        ORDER BY a.created_at DESC,a.id DESC LIMIT 1
    """, (owner,))
    row = cur.fetchone()
    check(row is not None, "No previously graded real coursework submission for this QA learner")
    assignment, raw_hash, code, raw_grade, count = row
    check(sha256(code.encode("utf-8")).digest() == raw_hash, "Original submission differs from its stored hash")
    return assignment, raw_hash, code, json.loads(raw_grade), count


def projected_attempt(cur, owner, assignment, raw_hash, code, grade):
    cur.execute("""
        SELECT p.attempt_id,p.score,p.verdict,p.submitted_answer,p.test_result,p.grading_detail,p.status,
               (SELECT COUNT(*) FROM codegang.problem_attempts x WHERE x.user_id=u.user_id AND x.problem_id=a.problem_id)
        FROM coursework_rehearsal.migration_assignments a
        JOIN coursework_rehearsal.migration_users u ON u.legacy_user_id=a.legacy_user_id
        JOIN coursework_rehearsal.migration_submissions s ON s.assignment_id=a.assignment_id
        JOIN codegang.problem_attempts p ON p.attempt_id=s.attempt_id AND p.problem_id=a.problem_id AND p.user_id=u.user_id
        WHERE a.legacy_user_id=%s AND a.assignment_id=%s AND s.code_hash=%s
    """, (owner, assignment, raw_hash))
    rows = cur.fetchall()
    check(len(rows) == 1, "Expected one v1.2 attempt with this source submission and learner")
    attempt, score, verdict, answer, evidence, detail, status, count = rows[0]
    expected_verdict = {"정답": "CORRECT", "오류": "WRONG", "의도와 다름": "OFF_INTENT"}
    check((score, verdict, answer, status) == (grade["score"], expected_verdict[grade["verdict"]], code, "GRADED"),
          "The v1.2 grade, learner response or completion state differs from the original")
    check(json.loads(detail) == grade, "The full original grade was not preserved")
    run = grade["run_result"]
    failed = [f["test"] for f in run["failures"]] if "failures" in run else run["failed"]
    check(json.loads(evidence) == {"passed": run["passed"], "total": run["total"], "failed": failed, "error": run.get("error")},
          "The v1.2 execution evidence differs from the original")
    return {"attempt_id": attempt, "score": score, "attempt_count": count}


def coursework_state(app, other, cur, owner, after):
    source = source_submission(cur, owner)
    assignment, raw_hash, code, grade, count = source
    projected = projected_attempt(cur, owner, assignment, raw_hash, code, grade) if after else None
    if after:
        check(projected["attempt_count"] == count, "The v1.2 owner has a different submission count")
    other.request("POST", f"/api/coursework/{assignment}/submit", {"code": "pass"}, status=404)
    current = app.request("GET", "/api/coursework/current")
    expected_header = "codegang-v1.2" if after else None
    check(app.coursework_source == expected_header, "Current coursework was served by an unexpected storage path")
    first = None
    for _ in range(2):
        result = app.request("POST", f"/api/coursework/{assignment}/submit", {"code": code})["assignment"]
        check(app.coursework_source == expected_header, "Replay was served by an unexpected storage path")
        check(result["id"] == assignment and result["submission_code"] == code and result["status"] == "graded" and
              result["grade"] == {k: grade[k] for k in ("score", "verdict", "feedback")}, "Replayed grade differs")
        check(first is None or first == result, "Two identical submissions returned different responses")
        first = result
    check(app.request("GET", "/api/coursework/current") == current, "Replay changed the current coursework")
    check(source_submission(cur, owner) == source, "Replay changed the source grade or submission count")
    if after:
        check(projected_attempt(cur, owner, assignment, raw_hash, code, grade) == projected,
              "Replay changed the v1.2 attempt identity, score or count")
    return ({"assignment": assignment, "raw_hash": raw_hash.hex(), "score": grade["score"], "submissions": count,
             "current_sha256": digest(current), "response_sha256": digest(first)}, projected)


def run(phase, path):
    after = phase == "after"
    check(path.is_file() if after else not path.exists(), "Expected an existing baseline only in the after phase")
    baseline = json.loads(path.read_text(encoding="utf-8")) if after else None
    roles = {key: os.environ[f"REHEARSAL_{key.upper()}_USER"] for key in ("project", "studio", "coursework")}
    check(set(roles.values()) <= QA_USERS and roles["studio"] != roles["coursework"],
          "Select the two approved, distinct QA owners for Studio and coursework")
    with isolated_db() as db, db.cursor() as cur, ExitStack() as stack:
        learners = {name: stack.enter_context(qa_credentials(cur, name)) for name in set(roles.values())}
        result = {"marker_sha256": digest(os.environ["COURSEWORK_REHEARSAL_TOKEN"]),
                  "owners": {role: learners[name][0] for role, name in roles.items()}}
        for visit in range(2):
            apps = {}
            for name, (_, password) in learners.items():
                app = LocalApp()
                app.login(name, password)
                apps[name] = app
            try:
                state = {}
                state["project"] = project_state(apps[roles["project"]], cur, result["owners"]["project"])
                state["studio"] = studio_state(apps[roles["studio"]], cur, result["owners"]["studio"], not after and visit == 0)
                state["coursework"], projected = coursework_state(
                    apps[roles["coursework"]], apps[roles["studio"]], cur, result["owners"]["coursework"], after)
                if visit:
                    check(state == result["state"], "Sign-out and fresh login changed learner data")
                result["state"] = state
            finally:
                for app in apps.values():
                    app.logout()
        if after:
            check(result == baseline, "Post-migration learner data differs from the pre-migration baseline")
        else:
            with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8") as out:
                json.dump(result, out, sort_keys=True)
        print(json.dumps({"phase": phase, **result["state"]["project"], "saved": state["studio"]["saved"],
                          "active": state["studio"]["active"], "completed_studio": state["studio"]["completed"],
                          "coursework_score": state["coursework"]["score"], "source_submissions": state["coursework"]["submissions"],
                          "v12": projected}, ensure_ascii=False))


if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("phase", choices=("before", "after"))
    args.add_argument("baseline", type=Path)
    options = args.parse_args()
    run(options.phase, options.baseline)
