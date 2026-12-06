"""Exercise next-project assignment on the shipped sample catalog in an isolated Compose stack."""

from pathlib import Path
from uuid import uuid4

from backend.tests.check_demo_migration import require_test_project
from backend.tests.demo_flow import Client
from backend.tests.explanation_flow import web_port
from backend.tests.placement_flow import complete_step, read, register, submit_body


NEXT = "/api/recommendations/next"
CHECK = "/api/recommendations/level-check"
START = "/api/recommendations/start"
SOLUTION = """def count_at_least(scores, minimum):
    count = 0
    for score in scores:
        if score >= minimum:
            count += 1
    return count"""


def relogin(client, credentials):
    client.request("POST", "/api/auth/logout", {}, status=204)
    client.request("GET", "/api/auth/me", status=401)
    returning = Client(client.port)
    returning.request("POST", "/api/auth/login", credentials)
    return returning


def check_intermediate_gate(client, old_path, before, waiting):
    assert (waiting["action"], waiting["nextLevel"], waiting["assessment"]) == ("assess", None, None)
    client.request("POST", START, {"decisionKey": waiting["decisionKey"]}, status=409)
    form = client.request("GET", CHECK)
    assert form["result"] is None and "tests" not in form
    body = {"version": form["version"], "submissionKey": str(uuid4()),
            "code": "def count_at_least(scores, minimum):\n    return 0"}
    failed = client.request("POST", CHECK, body)
    assert not failed["qualified"] and failed["passed"] < failed["total"]
    beginner = client.request("GET", NEXT)
    assert beginner["action"] == "start" and beginner["nextLevel"] == "BEGINNER"
    assert beginner["assessment"] == failed and client.request("GET", old_path) == before
    body = {**body, "submissionKey": str(uuid4()), "code": SOLUTION}
    passed = client.request("POST", CHECK, body)
    assert passed["qualified"] and passed["passed"] == passed["total"]
    assert client.request("POST", CHECK, body) == passed
    assert client.request("GET", CHECK)["result"] == passed
    client.request("POST", START, {"decisionKey": beginner["decisionKey"]}, status=409)
    assert client.request("GET", old_path) == before
    decision = client.request("GET", NEXT)
    assert decision["assessment"] == passed and decision["nextLevel"] == "INTERMEDIATE"
    return decision


def run():
    require_test_project()
    root = Path("content")
    manifest = read(root / "manifest.json")
    form = read(root / manifest["placementForm"])
    courses = {(course["slug"], course["version"]): course
               for course in (read(root / path) for path in manifest["projects"])}
    port = web_port()
    for band in form["bands"]:
        client, credentials = register(port)
        placed = client.request("POST", "/api/placement/attempts", submit_body(form, band["minScore"]))
        course = courses[(placed["projectSlug"], placed["projectVersion"])]
        old_path = f"/api/projects/{course['slug']}?version={course['version']}"
        assert client.request("GET", NEXT)["action"] == "continue"
        for step in course["steps"]:
            complete_step(client, course, step)
        before = client.request("GET", old_path)
        assert before["progress"]["score"] == 100 and before["progress"]["completed"] == len(course["steps"])
        client = relogin(client, credentials)
        assert client.request("GET", old_path) == before
        decision = client.request("GET", NEXT)
        if band["level"] == "intermediate":
            decision = check_intermediate_gate(client, old_path, before, decision)
            expected_kind = "function"
        else:
            assert decision["nextLevel"] == "BEGINNER" and decision["assessment"] is None
            expected_kind = "blank"
        assert decision["action"] == "start"
        client = relogin(client, credentials)
        assert client.request("GET", NEXT) == decision
        body = {"decisionKey": decision["decisionKey"]}
        started = client.request("POST", START, body)
        assert started == {"projectSlug": decision["projectSlug"], "projectVersion": decision["projectVersion"]}
        client = relogin(client, credentials)
        assert client.request("GET", "/api/auth/me")["projectSlug"] == started["projectSlug"]
        assert client.request("POST", START, body) == started
        project = client.request("GET", "/api/projects/" + started["projectSlug"])
        assert project["version"] == started["projectVersion"] and project["nextLevel"] == decision["nextLevel"]
        assert project["quiz"]["kind"] == expected_kind and project["progress"]["score"] == 0
        assert client.request("GET", old_path) == before
        print(f"{band['level']} -> {decision['nextLevel']}: re-login preserved previous and next project pins.")


if __name__ == "__main__":
    run()
