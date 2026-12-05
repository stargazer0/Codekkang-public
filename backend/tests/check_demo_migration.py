"""Integration checks for the dedicated Compose CI database. Run from the repository root."""

import argparse
import os
import secrets
import subprocess
import sys

from backend.app.passwords import hash_password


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


def provision(password):
    require_test_project()
    env = dict(os.environ, DEMO_PASSWORD_HASH=hash_password(password))
    env.pop("DEMO_TEST_PASSWORD", None)
    subprocess.run([sys.executable, "backend/migrations/provision_demo.py"], env=env, check=True)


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


def check_row_counts():
    expected = {
        "users": 1, "assignments": 1, "project_versions": 1, "steps": 1, "questions": 1,
        "sessions": 0, "quiz_attempts": 0, "step_progress": 0,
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
        assert delimiter and set(privileges.split(", ")).issubset(allowed), "Unexpected runtime privileges"
        assert "WITH GRANT OPTION" not in grant.upper(), "Runtime account can grant privileges"
    assert query("SELECT version FROM schema_migrations ORDER BY version", app_user=True) == ["1", "2"]


def verify(mode):
    assert query("SELECT version FROM schema_migrations") == ["1"], "Expected a v1 baseline"
    provision(os.environ["DEMO_TEST_PASSWORD"])
    check_row_counts()
    provision(secrets.token_urlsafe(32))
    check_row_counts()
    check_runtime_grants()
    if mode == "existing-v1":
        check_v1_data()
    print(f"{mode}: provisioning and reapplication passed; migration versions, counts and grants verified.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["prepare-v1", "fresh", "existing-v1"])
    mode = parser.parse_args().mode
    if mode == "prepare-v1":
        prepare_v1()
    else:
        verify(mode)
