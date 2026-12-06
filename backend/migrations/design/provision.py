"""Provision the independent MariaDB design without altering the current application schema."""

import argparse
from contextlib import closing
import json
import os
from pathlib import Path
import re
import sys

import pymysql

from backend.app.concept_catalog import load_curriculum
from .structure import signatures
from . import upgrade_v12


HERE = Path(__file__).resolve().parent
ACCOUNTS = {"codegang": ("codegang_app", "DESIGN_DB_PASSWORD"),
            "codegang_test": ("codegang_test_app", "DESIGN_TEST_DB_PASSWORD")}
DML = {"SELECT", "INSERT", "UPDATE", "DELETE"}


class ProvisionError(Exception):
    pass


def sql_statements(filename, prefix):
    # The canonical files use exactly one semicolon per statement. Refuse
    # unrecognized content instead of executing the supplier's setup/teardown.
    text = (HERE / filename).read_text(encoding="utf8").strip()
    pieces = [part.strip() for part in text.removesuffix(";").split(";")]
    result = {}
    for statement in pieces:
        match = re.match(rf"{re.escape(prefix)}([a-z_]+) \(", statement)
        if not match or match[1] in result:
            raise ProvisionError(f"Unexpected statement in {filename}.")
        result[match[1]] = statement
    if not text.endswith(";") or len(result) != 19:
        raise ProvisionError(f"Expected 19 complete statements in {filename}.")
    return result


def connect(user, password):
    return pymysql.connect(host=os.getenv("DESIGN_DB_HOST", "localhost"),
                           port=int(os.getenv("DESIGN_DB_PORT", "3306")),
                           unix_socket=os.getenv("DESIGN_DB_SOCKET") or None,
                           user=user, password=password, charset="utf8mb4",
                           autocommit=True, connect_timeout=8, read_timeout=60, write_timeout=60)


def inspect_schema(cursor, database, reference, upgrading=False):
    cursor.execute("""
        SELECT DEFAULT_CHARACTER_SET_NAME, DEFAULT_COLLATION_NAME FROM information_schema.SCHEMATA
        WHERE SCHEMA_NAME=%s
    """, (database,))
    row = cursor.fetchone()
    if row is None:
        return None
    if row != ("utf8mb4", "utf8mb4_unicode_ci"):
        raise ProvisionError(f"{database} has an incompatible default character set or collation.")
    for view, column in (("TRIGGERS", "TRIGGER_SCHEMA"), ("ROUTINES", "ROUTINE_SCHEMA"), ("EVENTS", "EVENT_SCHEMA")):
        cursor.execute(f"SELECT 1 FROM information_schema.{view} WHERE {column}=%s LIMIT 1", (database,))
        if cursor.fetchone():
            raise ProvisionError(f"{database} has unexpected {view.lower()}.")
    actual = signatures(cursor, database)
    allowed = {table: {signature} for table, signature in reference.items()}
    if upgrading:
        for table, signature in upgrade_v12.V11.items():
            allowed[table].add(signature)
        allowed["problems"].add(upgrade_v12.STAGED_PROBLEMS)
    conflicts = sorted(table for table, signature in actual.items() if signature not in allowed.get(table, ()))
    if conflicts:
        raise ProvisionError("Existing tables differ from the design: " + ", ".join(conflicts))
    return actual


def check_runtime_account(cursor, database, account, password):
    cursor.execute("SELECT Host FROM mysql.user WHERE User=%s", (account,))
    hosts = cursor.fetchall()
    if not hosts:
        return False
    if hosts != (("%",),):
        raise ProvisionError("Runtime account has unexpected host entries.")
    cursor.execute(f"SHOW GRANTS FOR '{account}'@'%'")
    # Schema grants interpret underscores as wildcards, even inside backticks.
    pattern = database.replace("_", "\\_")
    for (grant,) in cursor.fetchall():
        privileges, _, target = grant.removeprefix("GRANT ").partition(" ON ")
        scope, _, _ = target.partition(" TO ")
        usage = privileges == "USAGE" and scope == "*.*"
        local = scope == f"`{pattern}`.*" and set(privileges.split(", ")).issubset(DML)
        if "WITH GRANT OPTION" in grant.upper() or not (usage or local):
            raise ProvisionError("Runtime account has privileges outside its application scope.")
    # Never replace an existing password. Validate the supplied secret before
    # adding a missing grant left by an interrupted run.
    with closing(connect(account, password)) as runtime, runtime.cursor() as check:
        check.execute("SELECT CURRENT_USER()")
        if check.fetchone() != (account + "@%",):
            raise ProvisionError("Runtime login resolved to a different database account.")
    return True


def seed_live(cursor):
    rows = json.loads((HERE / "base_concepts.json").read_text(encoding="utf8"))
    supplied = {row[0] for row in rows}
    categories = {"python": "PYTHON", "structures": "DATA_STRUCTURE",
                  "algorithms": "ALGORITHM", "techniques": "ALGORITHM"}
    for name, entry in load_curriculum().items():
        if name not in supplied:
            rows.append((name, categories[entry["section"]], entry["summary"], entry["description"], "BASIC"))
    for row in rows:
        cursor.execute("""
            INSERT INTO concepts(name,category,summary,description,source)
            SELECT %s,%s,%s,%s,%s FROM DUAL WHERE NOT EXISTS
                (SELECT 1 FROM concepts WHERE name=%s)
        """, (*row, row[0]))


def publish_dictionary():
    account, variable = ACCOUNTS["codegang"]
    with closing(connect(account, os.environ[variable])) as connection, connection.cursor() as cursor:
        connection.select_db("codegang")
        cursor.execute("SELECT GET_LOCK(%s,30)", ("ccleccle.design.codegang",))
        if cursor.fetchone() != (1,):
            raise ProvisionError("Another provisioner holds the design lock.")
        connection.begin()
        seed_live(cursor)
        connection.commit()


def run(command, database, metadata_path=None):
    definitions = sql_statements("schema.sql", "CREATE TABLE ")
    reference = json.loads((HERE / "reference.json").read_text(encoding="utf8"))
    if definitions.keys() != reference.keys():
        raise ProvisionError("Canonical table set and integrity reference disagree.")
    if command == "test-fixtures":
        fixtures = sql_statements("fixtures.sql", "INSERT INTO codegang_test.")
        if database != "codegang_test" or fixtures.keys() != reference.keys():
            raise ProvisionError("Fixture command requires the separate test schema and all 19 fixture groups.")
    admin = os.getenv("DESIGN_DB_ADMIN_USER", "root")
    admin_password = os.getenv("DESIGN_DB_ADMIN_PASSWORD", "")
    account, variable = ACCOUNTS[database]
    password = os.getenv(variable, "")
    if command not in {"check", "upgrade"}:
        other = "DESIGN_DB_PASSWORD" if database == "codegang_test" else "DESIGN_TEST_DB_PASSWORD"
        if len(password) < 32 or password in (admin_password, os.getenv(other, "")):
            raise ProvisionError(f"Supply a separate generated secret of at least 32 characters in {variable}.")
    with closing(connect(admin, admin_password)) as connection, connection.cursor() as cursor:
        cursor.execute("SELECT VERSION(), @@foreign_key_checks, @@unique_checks, @@check_constraint_checks")
        version, *checks = cursor.fetchone()
        release = re.match(r"(?:5\.5\.5-)?(\d+)\.(\d+)", version)
        if ("MariaDB" not in version or not release or tuple(map(int, release.groups())) < (10, 6)
                or checks != [1, 1, 1]):
            raise ProvisionError("MariaDB 10.6+ with foreign keys, unique keys and check constraints enabled is required.")
        cursor.execute("SELECT GET_LOCK(%s,30)", ("ccleccle.design." + database,))
        if cursor.fetchone() != (1,):
            raise ProvisionError("Another provisioner holds the design lock.")
        actual = inspect_schema(cursor, database, reference, upgrading=command == "upgrade")
        if command == "upgrade":
            if actual is None:
                raise ProvisionError(f"{database} is absent.")
            connection.select_db(database)
            upgrade_v12.upgrade(connection, cursor, actual, reference, definitions, upgrade_v12.load_metadata(metadata_path))
            if inspect_schema(cursor, database, reference) != reference:
                raise ProvisionError("Upgraded schema did not match the v1.2 reference.")
            return
        if command == "check":
            if actual != reference:
                raise ProvisionError(f"{database} is absent or incomplete.")
            return
        if command == "test-fixtures" and actual:
            for table in actual:
                cursor.execute(f"SELECT 1 FROM `{database}`.`{table}` LIMIT 1")
                if cursor.fetchone():
                    raise ProvisionError("Test fixtures require an empty codegang_test database. Existing rows were preserved.")
        exists = check_runtime_account(cursor, database, account, password)
        if actual is None:
            cursor.execute(f"CREATE DATABASE `{database}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
        connection.select_db(database)
        for table, statement in definitions.items():
            if table not in (actual or {}):
                cursor.execute(statement)
        if inspect_schema(cursor, database, reference) != reference:
            raise ProvisionError("Schema did not pass the post-install integrity check.")
        if not exists:
            cursor.execute("CREATE USER %s@%s IDENTIFIED BY %s", (account, "%", password))
        pattern = database.replace("_", "\\_")
        cursor.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON `{pattern}`.* TO '{account}'@'%'")
        check_runtime_account(cursor, database, account, password)
        connection.begin()
        if command == "test-fixtures":
            for statement in fixtures.values():
                cursor.execute(statement)
        else:
            seed_live(cursor)
        connection.commit()
        # Closing the session releases the named lock and rolls back unfinished DML.


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("live").set_defaults(database="codegang")
    commands.add_parser("publish-dictionary").set_defaults(database="codegang")
    commands.add_parser("test-fixtures").set_defaults(database="codegang_test")
    commands.add_parser("check").add_argument("--database", required=True, choices=ACCOUNTS)
    upgrade_parser = commands.add_parser("upgrade")
    upgrade_parser.add_argument("--database", required=True, choices=ACCOUNTS)
    upgrade_parser.add_argument("--problem-metadata", type=Path,
                                help="Reviewed JSON test metadata for existing blank/function problems")
    args = parser.parse_args()
    try:
        if args.command == "publish-dictionary":
            if not os.getenv("DESIGN_DB_PASSWORD"):
                raise ProvisionError("Supply DESIGN_DB_PASSWORD for the existing codegang publisher.")
            publish_dictionary()
            print("codegang: published the shared dictionary.")
            return 0
        run(args.command, args.database, getattr(args, "problem_metadata", None))
    except (ProvisionError, upgrade_v12.UpgradeError) as error:
        print(error, file=sys.stderr)
        return 1
    except pymysql.MySQLError as error:
        # Never echo the query, server diagnostics, credentials or fixture values.
        code = error.args[0] if error.args and isinstance(error.args[0], int) else "unknown"
        print(f"MariaDB failed during {args.command} (error {code}).", file=sys.stderr)
        return 1
    print(f"{args.database}: design v1.2, 19 verified tables ({args.command}).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
