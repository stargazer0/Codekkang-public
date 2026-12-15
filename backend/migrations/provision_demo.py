"""Validate or publish the learning catalog and provision the running Compose db."""

import argparse
import os
from pathlib import Path
import subprocess
import sys

if not __package__:
    # The CLI is also run by file path from the deployment and CI scripts.
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from backend.migrations.catalog import load_catalog, publication_sql


MIGRATIONS = Path(__file__).resolve().parent
PROJECT = MIGRATIONS.parents[1] / "content" / "projects" / "lunch-total-v1.sql"
DEFAULT_MANIFEST = MIGRATIONS.parents[1] / "content" / "manifest.json"
DEFAULT_COMPOSE = MIGRATIONS.parents[1] / "infra" / "local" / "compose.yaml"

# Read names and the socket password from the running container. Version 1's
# init script permits these same identifier characters. The input stream is SQL.
DB_CLIENT = r"""
case "$MARIADB_DATABASE" in ''|*[!A-Za-z0-9_]*) echo 'Invalid DB_NAME' >&2; exit 2;; esac
case "$MARIADB_USER" in ''|*[!A-Za-z0-9_]*) echo 'Invalid DB_USER' >&2; exit 2;; esac
export MYSQL_PWD="$MARIADB_ROOT_PASSWORD"
sed -e "s/__M1_DB__/$MARIADB_DATABASE/g" -e "s/__M1_USER__/$MARIADB_USER/g" |
    mariadb --protocol=socket --user=root --database="$MARIADB_DATABASE" \
        --default-character-set=utf8mb4 --batch --skip-reconnect
"""


def provision(args: argparse.Namespace, password_hash: str) -> int:
    release = load_catalog(args.manifest)
    if args.check:
        print(f"Catalog valid: placement v{release.form['version']}, {len(release.projects)} projects.")
        return 0
    if not (
        32 <= len(password_hash) <= 255
        and password_hash.isascii()
        and password_hash.isprintable()
    ):
        raise ValueError("DEMO_PASSWORD_HASH must contain an ASCII password hash (32–255 characters).")

    # Only hex digits enter the SQL string literal. MariaDB DDL commits implicitly.
    # One session holds the lock across DDL and the separate seed transaction.
    encoded = password_hash.encode("ascii").hex()
    sql = "\n".join([
        (MIGRATIONS / "003_learning_schema.sql").read_text(encoding="utf-8"),
        (MIGRATIONS / "005_catalog_schema.sql").read_text(encoding="utf-8"),
        (MIGRATIONS / "006_personalization_schema.sql").read_text(encoding="utf-8"),
        (MIGRATIONS / "007_explanation_schema.sql").read_text(encoding="utf-8"),
        (MIGRATIONS / "008_coursework_schema.sql").read_text(encoding="utf-8"),
        (MIGRATIONS / "010_level_check_schema.sql").read_text(encoding="utf-8"),
        (MIGRATIONS / "011_dictionary_vocabulary.sql").read_text(encoding="utf-8"),
        (MIGRATIONS / "012_vocabulary_status.sql").read_text(encoding="utf-8"),
        (MIGRATIONS / "013_interest_projects.sql").read_text(encoding="utf-8"),
        (MIGRATIONS / "014_studio_projects.sql").read_text(encoding="utf-8"),
        (MIGRATIONS / "015_studio_candidate_rounds.sql").read_text(encoding="utf-8"),
        (MIGRATIONS / "016_studio_ai_bank.sql").read_text(encoding="utf-8"),
        "DELIMITER |",
        "IF NOT EXISTS (SELECT 1 FROM schema_migrations WHERE version = 15) THEN",
        *((MIGRATIONS / name).read_text(encoding="utf-8") for name in (
            "017_study.sql", "portal_admin.sql", "portal_words.sql", "portal_practice.sql",
        )),
        "END IF|",
        "DELIMITER ;",
        (MIGRATIONS / "018_ai_failures.sql").read_text(encoding="utf-8"),
        (MIGRATIONS / "019_studio_shelf.sql").read_text(encoding="utf-8"),
        (MIGRATIONS / "020_focus_concepts.sql").read_text(encoding="utf-8"),
        "START TRANSACTION;",
        f"SET @demo_password_hash = UNHEX('{encoded}');",
        PROJECT.read_text(encoding="utf-8"),
        (MIGRATIONS / "004_demo_seed.sql").read_text(encoding="utf-8"),
        publication_sql(release),
        # Preserve the dated project history without retroactive attendance or XP.
        """INSERT INTO study_events(user_id,study_date,created_at,kind,menu,ref,title,correct,data)
           SELECT h.user_id,DATE(h.stamp),h.stamp,'project','project',
                  CONCAT('project:',h.project_slug,':',h.version,':',h.question_id),v.title,h.is_correct,'{}'
           FROM (
                SELECT user_id,project_slug,version,question_id,is_correct,attempted_at+INTERVAL 9 HOUR AS stamp
                  FROM quiz_attempts WHERE attempted_at IS NOT NULL
                UNION ALL
                SELECT user_id,project_slug,version,question_id,is_correct,attempted_at+INTERVAL 9 HOUR
                  FROM project_responses WHERE attempted_at IS NOT NULL
           ) h JOIN project_versions v ON (v.slug,v.version)=(h.project_slug,h.version)
           WHERE NOT EXISTS (SELECT 1 FROM schema_migrations WHERE version=15)
           ORDER BY h.stamp;""",
        """INSERT INTO learner_projects (user_id, project_slug, version)
           SELECT a.user_id, a.project_slug, a.version FROM assignments a
           LEFT JOIN learner_projects p USING (user_id, project_slug, version)
           WHERE p.user_id IS NULL;""",
        "INSERT INTO schema_migrations (version) VALUES (3), (4), (5), (6), (8), (9), (10), (11), (12), (13), (14), (15), (16), (17), (18) ON DUPLICATE KEY UPDATE version = VALUES(version);",
        "COMMIT;",
        "DO RELEASE_LOCK(@migration_lock);",
        "SELECT 'ccle_catalog_committed';",
    ])
    command = ["sudo", "-n", "/usr/bin/docker"] if args.sudo else ["docker"]
    command.append("compose")
    if args.env_file:
        command.extend(["--env-file", args.env_file])
    compose_files = args.file
    if not compose_files and os.environ.get("COMPOSE_FILE"):
        separator = os.getenv("COMPOSE_PATH_SEPARATOR") or os.pathsep
        compose_files = os.environ["COMPOSE_FILE"].split(separator)
    for path in compose_files or [DEFAULT_COMPOSE]:
        command.extend(["-f", str(path)])
    project_name = args.project_name or os.getenv("COMPOSE_PROJECT_NAME")
    if project_name:
        command.extend(["-p", project_name])
    command.extend(["exec", "-T", "db", "sh", "-ec", DB_CLIENT])
    child_env = os.environ.copy()
    child_env.pop("DEMO_PASSWORD_HASH", None)
    result = subprocess.run(command, input=sql.encode("utf-8"), capture_output=True, env=child_env)
    if result.returncode or result.stdout.splitlines()[-1:] != [b"ccle_catalog_committed"]:
        # The client can include the failing statement in its diagnostics.
        error = result.stderr.decode("utf-8", errors="replace")
        for secret in (encoded, password_hash):
            error = error.replace(secret, "[redacted]")
        print(error.strip() or "MariaDB did not confirm the committed catalog.", file=sys.stderr)
        return result.returncode or 1
    print(f"MariaDB schema version 18 and placement v{release.form['version']} are ready.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog="Export DEMO_PASSWORD_HASH, then run: python3 backend/migrations/provision_demo.py "
        "--env-file .env -f infra/local/compose.yaml",
    )
    parser.add_argument("--sudo", action="store_true", help="run Docker through sudo -n /usr/bin/docker")
    parser.add_argument("--env-file", help="Compose environment file path")
    parser.add_argument("--check", action="store_true", help="validate the catalog offline and exit")
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST, help="catalog manifest JSON path")
    parser.add_argument(
        "-f", "--file", action="append",
        help="Compose file, repeatable (default: infra/local/compose.yaml)",
    )
    parser.add_argument("-p", "--project-name", help="Compose project name; defaults to the Compose setting")
    try:
        return provision(parser.parse_args(), os.getenv("DEMO_PASSWORD_HASH", ""))
    except (OSError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
