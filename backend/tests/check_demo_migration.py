"""Integration checks for the dedicated Compose CI database. Run from the repository root."""

import argparse
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import sys

from backend.app.passwords import hash_password
from backend.migrations.catalog import canonical, sql_text


def require_test_project():
    if not os.environ.get("COMPOSE_PROJECT_NAME", "").startswith("codekkang-ci-"):
        raise SystemExit("These fixtures require a disposable codekkang-ci-* Compose project.")


def query(sql, *, app_user=False):
    require_test_project()
    if app_user:
        connect = (
            'export MYSQL_PWD="$MARIADB_PASSWORD"\n'
            'exec mariadb --protocol=tcp --host=127.0.0.1 --user="$MARIADB_USER" '
        )
    else:
        connect = 'export MYSQL_PWD="$MARIADB_ROOT_PASSWORD"\nexec mariadb --protocol=socket --user=root '
    command = [
        "docker", "compose", "exec", "-T", "db", "sh", "-ec",
        connect + '--database="$MARIADB_DATABASE" --batch --skip-column-names',
    ]
    result = subprocess.run(command, input=sql, text=True, encoding="utf-8", capture_output=True)
    if result.returncode:
        raise RuntimeError(f"MariaDB query failed (exit {result.returncode}): {result.stderr.strip()}")
    return result.stdout.splitlines()


def provision(password, manifest=None):
    require_test_project()
    env = dict(os.environ, DEMO_PASSWORD_HASH=hash_password(password))
    env.pop("DEMO_TEST_PASSWORD", None)
    command = [sys.executable, "backend/migrations/provision_demo.py"]
    if manifest is not None:
        command.extend(["--manifest", str(manifest)])
    subprocess.run(command, env=env, check=True)


def prepare_v1():
    assert query("SELECT version FROM schema_migrations") == ["1"], "Expected a v1-only database"
    query("""
        UPDATE schema_migrations SET applied_at = '2025-01-02 03:04:05' WHERE version = 1;
        CREATE TABLE legacy_notes (id INT PRIMARY KEY, note VARCHAR(80) NOT NULL);
        INSERT INTO legacy_notes VALUES (17, 'keep across upgrade');
    """)


def check_v1_data():
    assert query("SELECT id, note FROM legacy_notes") == ["17\tkeep across upgrade"]
    assert query("SELECT applied_at FROM schema_migrations WHERE version = 1") == [
        "2025-01-02 03:04:05"
    ]


def prepare_v2():
    """Recreate a populated M2 installation with the original application privileges."""
    prepare_v1()
    database, app = query("SELECT DATABASE(), SUBSTRING_INDEX(CURRENT_USER(),'@',1)", app_user=True)[0].split("\t")
    assert all(re.fullmatch(r"[A-Za-z0-9_]+", value) for value in [database, app])
    migrations = Path("backend/migrations")
    schema = (migrations / "003_learning_schema.sql").read_text(encoding="utf-8")
    encoded = hash_password(os.environ["DEMO_TEST_PASSWORD"]).encode("ascii").hex()
    query("\n".join([
        schema.replace("__M1_DB__", database).replace("__M1_USER__", app),
        "START TRANSACTION;",
        f"SET @demo_password_hash=UNHEX('{encoded}');",
        Path("content/projects/lunch-total-v1.sql").read_text(encoding="utf-8"),
        (migrations / "004_demo_seed.sql").read_text(encoding="utf-8"),
        "COMMIT;",
    ]))
    query("""
        INSERT INTO users (username, password_hash) SELECT 'v2_learner', password_hash FROM users WHERE username='demo';
        SET @old_user = LAST_INSERT_ID();
        INSERT INTO assignments VALUES (@old_user, 'lunch-total', 1);
        INSERT INTO step_progress VALUES (@old_user, 'lunch-total', 1, 'sum-prices', 100);
        INSERT INTO quiz_attempts VALUES (@old_user, UUID(), 'lunch-total', 1, 'total', 1, 1, 100);
    """)
    assert query("SELECT MAX(version) FROM schema_migrations") == ["2"]


def check_v2_data():
    assert query("""
        SELECT a.project_slug, a.version, p.score, q.is_correct FROM users u
        JOIN assignments a ON a.user_id=u.id JOIN step_progress p ON p.user_id=u.id
        JOIN quiz_attempts q ON q.user_id=u.id WHERE u.username='v2_learner'
    """) == ["lunch-total\t1\t100\t1"]


def prepare_v3():
    """Restore the M3 table layout with a learner halfway through market-list v2."""
    prepare_v2()
    database, app = query("SELECT DATABASE(), SUBSTRING_INDEX(CURRENT_USER(),'@',1)", app_user=True)[0].split("\t")
    assert all(re.fullmatch(r"[A-Za-z0-9_]+", value) for value in (database, app))
    schema = Path("backend/migrations/005_catalog_schema.sql").read_text(encoding="utf-8")
    query(schema.replace("__M1_DB__", database).replace("__M1_USER__", app))
    course = json.loads(Path("content/projects/sample-market-list-v2.json").read_text(encoding="utf-8"))
    form = json.loads(Path("content/placement/sample-v2.json").read_text(encoding="utf-8"))
    insert_steps = []
    for step in course["steps"]:
        fields = ", ".join(sql_text(step[k]) for k in ("id", "title", "code", "concept", "hint"))
        insert_steps.append(f"INSERT INTO steps VALUES ('sample-market-list',2,{fields});")
    query(f"""
        START TRANSACTION;
        INSERT INTO project_versions VALUES ('sample-market-list', 2, {sql_text(course["title"])});
        INSERT INTO course_projects VALUES ('sample-market-list', 2, {sql_text(canonical(course))});
        {chr(10).join(insert_steps)}
        INSERT INTO placement_forms VALUES (2, {sql_text(canonical(form))});
        INSERT INTO active_placement VALUES (1, 2);
        INSERT INTO users (username, password_hash) SELECT 'v3_learner', password_hash FROM users WHERE username='demo';
        SET @learner=LAST_INSERT_ID();
        INSERT INTO assignments VALUES (@learner,'sample-market-list',2);
        INSERT INTO placement_results VALUES (@learner,2,2,'basic','sample-market-list',2,UUID(),'{{"variables":1,"lists":0,"loops":0}}');
        INSERT INTO step_progress VALUES (@learner,'sample-market-list',2,'add-item',100);
        INSERT INTO project_responses VALUES (@learner,UUID(),'sample-market-list',2,'append-item','"add"',0,0,0,2);
        INSERT INTO project_responses VALUES (@learner,UUID(),'sample-market-list',2,'append-item','"append"',1,50,1,2);
        INSERT INTO schema_migrations (version) VALUES (3);
        COMMIT;
    """)


def check_row_counts(mode):
    manifest_path = Path("content/manifest.json")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    projects = [json.loads((manifest_path.parent / p).read_text(encoding="utf-8"))
                for p in manifest["projects"] + manifest["practiceProjects"]]
    old_m3 = int(mode == "existing-v3")
    if old_m3 and all((p["slug"], p["version"]) != ("sample-market-list", 2) for p in projects):
        projects.append(json.loads(Path("content/projects/sample-market-list-v2.json").read_text(encoding="utf-8")))
    preserved = int(mode in {"existing-v2", "existing-v3"})
    users = 1 + preserved + old_m3
    expected = {
        "users": users, "assignments": users, "project_versions": 1 + len(projects),
        "steps": 1 + sum(len(p["steps"]) for p in projects), "questions": 1,
        "sessions": 0, "quiz_attempts": preserved, "step_progress": preserved + old_m3,
        "course_projects": len(projects), "placement_forms": 1 + old_m3, "active_placement": 1,
        "placement_drafts": 0, "placement_results": old_m3, "project_responses": 2 * old_m3,
        "user_vocabulary": 0, "recommendation_decisions": 0, "learner_projects": users,
        "explanation_attempts": 0, "coursework_assignments": 0, "coursework_submissions": 0,
        "email_link_challenges": 0, "account_email_links": 0,
        "recommendation_candidates": sum(len(pool) for pool in manifest["candidates"].values()),
    }
    counts = query(" UNION ALL ".join(f"SELECT '{table}', COUNT(*) FROM {table}" for table in expected))
    assert counts == [f"{table}\t{count}" for table, count in expected.items()], counts


def check_runtime_grants():
    grants = query("SHOW GRANTS", app_user=True)
    assert grants, "No grants returned for the runtime account"
    allowed = {"USAGE", "SELECT", "INSERT", "UPDATE", "DELETE"}
    for grant in grants:
        privileges, delimiter, _ = grant.upper().removeprefix("GRANT ").partition(" ON ")
        # The rest of SHOW GRANTS can contain credential metadata. Exclude it from failure messages.
        privileges = re.sub(r"UPDATE\s*\([^()]+\)", "UPDATE", privileges)
        assert delimiter and set(privileges.split(", ")).issubset(allowed), "Unexpected runtime privileges"
        assert "WITH GRANT OPTION" not in grant.upper(), "Runtime account can grant privileges"
    assert query("SELECT version FROM schema_migrations ORDER BY version", app_user=True) == ["1", "2", "3", "4", "5", "6", "7"]


def verify(mode):
    assert query("SELECT MAX(version) FROM schema_migrations") == [{"existing-v3": "3", "existing-v2": "2"}.get(mode, "1")]
    provision(os.environ["DEMO_TEST_PASSWORD"])
    check_row_counts(mode)
    provision(secrets.token_urlsafe(32))
    check_row_counts(mode)
    check_runtime_grants()
    if mode != "fresh":
        check_v1_data()
    if mode in {"existing-v2", "existing-v3"}:
        check_v2_data()
    if mode == "existing-v3":
        assert query("SELECT COUNT(*) FROM project_responses WHERE attempted_at IS NULL") == ["2"]
        assert query("""SELECT s.concept_id, p.score FROM step_progress p JOIN step_concepts s
                     USING(project_slug,version,step_id) WHERE p.project_slug='sample-market-list'""") == ["list-update\t100"]
    print(f"{mode}: provisioning and reapplication passed; migration versions, counts and grants verified.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["prepare-v1", "prepare-v2", "prepare-v3", "fresh", "existing-v1", "existing-v2", "existing-v3"])
    mode = parser.parse_args().mode
    if mode == "prepare-v1":
        prepare_v1()
    elif mode == "prepare-v2":
        prepare_v2()
    elif mode == "prepare-v3":
        prepare_v3()
    else:
        verify(mode)
