"""Exercise the sample-to-licensed catalog transition and real next-project assignment."""

import os
from pathlib import Path
from uuid import uuid4

from backend.tests.check_demo_migration import provision, require_test_project
from backend.tests.demo_flow import Client
from backend.tests.explanation_flow import web_port
from backend.tests.placement_flow import complete_step, read, register, submit_body


NEXT = "/api/recommendations/next"
CHECK = "/api/recommendations/level-check"
START = "/api/recommendations/start"
SOLUTION = """def hamming_distance(left, right):
    count = 0
    for i in range(len(left)):
        if left[i] != right[i]:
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
            "code": "def hamming_distance(left, right):\n    return 0"}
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


def check_sample_rollover(port, root, active_form):
    archived = root / "manifest-sample-v4.json"
    manifest = read(archived)
    sample_form = read(root / manifest["placementForm"])
    sample_course = read(root / manifest["projects"][0])
    old_path = f"/api/projects/{sample_course['slug']}?version={sample_course['version']}"
    sessions = []
    password = os.environ["DEMO_TEST_PASSWORD"]
    try:
        provision(password, archived)
        for _ in range(2):
            client, credentials = register(port)
            body = submit_body(sample_form, 0)
            placed = client.request("POST", "/api/placement/attempts", body)
            for step in sample_course["steps"]:
                complete_step(client, sample_course, step)
            decision = client.request("GET", NEXT)
            assert decision["action"] == "start" and decision["isSample"]
            sessions.append((client, credentials, body, placed, decision["decisionKey"]))
        started_client, _, _, _, started_key = sessions[1]
        started = started_client.request("POST", START, {"decisionKey": started_key})
        old_view = started_client.request("GET", old_path)
        draft, _ = register(port)
        assert draft.request("GET", "/api/placement")["version"] == sample_form["version"]
    finally:
        provision(password)
    pending, credentials, original_body, placement, expired_key = sessions[0]
    pending = relogin(pending, credentials)
    assert pending.request("POST", "/api/placement/attempts", original_body) == placement
    pending.request("POST", START, {"decisionKey": expired_key}, status=409)
    replacement = pending.request("GET", NEXT)
    assert replacement["action"] == "start" and replacement["isSample"] is False
    assert pending.request("GET", old_path)["progress"]["score"] == 100
    returned = relogin(started_client, sessions[1][1])
    assert returned.request("POST", START, {"decisionKey": started_key}) == started
    assert returned.request("GET", old_path) == old_view
    draft_result = draft.request("POST", "/api/placement/attempts", submit_body(sample_form, 0))
    assert draft_result["formVersion"] == sample_form["version"]
    assert draft_result["projectSlug"] == active_form["bands"][0]["projectSlug"]


def run():
    require_test_project()
    root = Path("content")
    manifest = read(root / "manifest.json")
    form = read(root / manifest["placementForm"])
    courses = {(course["slug"], course["version"]): course
               for course in (read(root / path) for path in manifest["projects"])}
    port = web_port()
    assert form["isSample"] is False
    check_sample_rollover(port, root, form)
    for band in form["bands"]:
        client, credentials = register(port)
        public_form = client.request("GET", "/api/placement")
        assert public_form["isSample"] is False and all(q["attribution"] for q in public_form["questions"])
        placed = client.request("POST", "/api/placement/attempts", submit_body(form, band["minScore"]))
        course = courses[(placed["projectSlug"], placed["projectVersion"])]
        old_path = f"/api/projects/{course['slug']}?version={course['version']}"
        initial = client.request("GET", old_path)
        assert initial["quiz"]["kind"] == "blank" and initial["nextLevel"] == "BEGINNER"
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
        assert decision["action"] == "start" and decision["isSample"] is False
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
        assert project["isSample"] is False and project["attribution"]["provider"] in {"Exercism", "Rosetta Code"}
        assert project["quiz"]["kind"] == expected_kind and project["progress"]["score"] == 0
        assert client.request("GET", old_path) == before
        print(f"{band['level']} -> {decision['nextLevel']}: re-login preserved previous and next project pins.")


if __name__ == "__main__":
    run()
