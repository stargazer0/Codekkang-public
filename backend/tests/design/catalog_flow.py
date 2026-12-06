"""Verify the catalog read switch against a disposable Compose learner database."""

from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import subprocess

from backend.tests.check_demo_migration import query, require_test_project
from backend.tests.demo_flow import Client, COMPLETE, PROJECT
from backend.tests.explanation_flow import web_port
from backend.tests.placement_flow import register


DICTIONARY = "/api/concept-dictionary"
CONCEPTS = "/api/coursework/concepts"


def switch_catalog(enabled):
    subprocess.run(
        ["docker", "compose", "up", "-d", "--wait", "--wait-timeout", "60", "--no-deps", "web"],
        env=dict(os.environ, CODEGANG_CATALOG_ENABLED="1" if enabled else "0"),
        check=True,
    )


def provision_dictionary():
    migrations = Path("backend/migrations/design")
    query("CREATE DATABASE codegang CHARACTER SET utf8mb4; USE codegang;\n"
          + (migrations / "schema.sql").read_text(encoding="utf-8"))
    query("""
        INSERT INTO codegang.concepts (name, summary, description, is_verified) VALUES
            ('CI queue', 'First in, first out', 'Remove the oldest item first.', TRUE),
            ('CI pending', 'Awaiting review', 'Unpublished entry.', FALSE);
    """)
    query((migrations / "catalog_reader.sql").read_text(encoding="utf-8"))
    for statement in (
        "SELECT email FROM codegang.users LIMIT 0",
        "SELECT created_by FROM codegang.concepts LIMIT 0",
        "UPDATE codegang.concepts SET is_verified = TRUE WHERE 1 = 0",
    ):
        try:
            query(statement, app_user=True)
        except RuntimeError as error:
            if "ERROR 1142" not in str(error) and "ERROR 1143" not in str(error):
                raise
        else:
            raise AssertionError(f"Unexpected permission for {statement}")


def run():
    require_test_project()
    port = web_port()
    demo = Client(port)
    demo.login()
    before = demo.request("GET", PROJECT)
    assert before["progress"] == COMPLETE
    saved = demo.request("PUT", "/api/vocabulary/arithmetic", {})
    demo.request("POST", "/api/auth/logout", {}, status=204)
    empty, credentials = register(port)
    legacy_choices = empty.request("GET", CONCEPTS)
    assert saved["term"] in legacy_choices["concepts"]

    provision_dictionary()
    switch_catalog(True)
    Client(port).request("GET", DICTIONARY, status=401)
    [entry] = empty.request("GET", DICTIONARY)["items"]
    concept_id = entry["id"]
    expected = {"name": "CI queue", "section": "other", "id": concept_id,
                "summary": "First in, first out", "description": "Remove the oldest item first."}
    assert entry == expected
    assert empty.request("GET", CONCEPTS) == {"concepts": [expected["name"]]}

    save_path = "/api/vocabulary/" + concept_id
    with ThreadPoolExecutor(max_workers=2) as pool:
        jobs = [pool.submit(empty.request, "PUT", save_path, {}) for _ in range(2)]
        first, second = (job.result() for job in jobs)
    assert first == second == {"id": concept_id, "term": expected["name"], "definition": expected["description"]}
    assert empty.request("GET", "/api/vocabulary") == {"items": [dict(first, section=entry["section"], status="REVIEW")]}
    memorized = {"id": concept_id, "status": "MEMORIZED"}
    assert empty.request("PATCH", save_path, {"status": "MEMORIZED"}) == memorized
    assert empty.request("PATCH", save_path, {"status": "MEMORIZED"}) == memorized
    assert empty.request("PUT", save_path, {}) == first
    another, _ = register(port)
    another.request("PATCH", save_path, {"status": "REVIEW"}, status=404)
    another.request("PUT", save_path, {})
    assert another.request("GET", "/api/vocabulary")["items"][0]["status"] == "REVIEW"
    empty.request("POST", "/api/auth/logout", {}, status=204)
    empty = Client(port)
    empty.request("POST", "/api/auth/login", credentials)
    assert empty.request("GET", "/api/vocabulary") == {"items": [dict(first, section=entry["section"], status="MEMORIZED")]}
    assert empty.request("PATCH", save_path, {"status": "REVIEW"}) == {"id": concept_id, "status": "REVIEW"}
    query("UPDATE codegang.concepts SET is_verified = FALSE WHERE name='CI queue'")
    assert empty.request("GET", DICTIONARY) == {"items": []}
    empty.request("PUT", save_path, {}, status=404)

    returning = Client(port)
    returning.login()
    assert returning.request("GET", PROJECT) == before
    [old_word] = returning.request("GET", "/api/vocabulary")["items"]
    assert old_word == dict(saved, section="python", status="REVIEW")
    assert returning.request("GET", CONCEPTS) == {"concepts": [saved["term"]]}
    switch_catalog(False)
    fresh, _ = register(port)
    assert fresh.request("GET", CONCEPTS) == legacy_choices
    assert concept_id not in {item["id"] for item in fresh.request("GET", DICTIONARY)["items"]}
    assert empty.request("GET", CONCEPTS) == {"concepts": [first["term"]]}
    assert returning.request("GET", PROJECT) == before
    print("Verified the design catalog, grants, personal vocabulary priority, re-login and rollback.")


if __name__ == "__main__":
    run()
