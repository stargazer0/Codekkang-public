"""Exercise registration, grading and publishing on a disposable MariaDB instance."""

from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import json
import os
from pathlib import Path
import secrets
from shutil import copytree
import subprocess
from tempfile import TemporaryDirectory
from threading import Barrier
from uuid import uuid4

from backend.tests.check_demo_migration import provision, query, require_test_project
from backend.tests.demo_flow import Client


PLACEMENT = "/api/placement/attempts"
PASSWORD = secrets.token_urlsafe(24)


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")


def register(port, *, interest=None):
    client = Client(port)
    credentials = {"username": "m3_" + uuid4().hex[:16], "password": PASSWORD}
    registration = {**credentials, "interest": interest} if interest is not None else credentials
    account = client.request("POST", "/api/auth/register", registration, status=201)
    assert account["username"] == credentials["username"] and account["projectSlug"] is None
    assert client.request("GET", "/api/auth/me") == account
    Client(port).request("POST", "/api/auth/register", credentials, status=409)
    return client, credentials


def submit_body(form, score):
    answers = {}
    for i, question in enumerate(form["questions"]):
        correct = question["correctIndex"]
        answers[question["id"]] = correct if i < score else (correct + 1) % len(question["choices"])
    return {"version": form["version"], "answers": answers, "submissionKey": str(uuid4())}


def submit_race(clients, body, *, same_key):
    barrier = Barrier(2)

    def send(i):
        data = dict(body)
        if i and not same_key:
            data["submissionKey"] = str(uuid4())
        barrier.wait(timeout=10)
        return clients[i].request("POST", PLACEMENT, data, status=(200, 409))

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(send, range(2)))
    statuses = [client.last_status for client in clients]
    if same_key:
        assert statuses == [200, 200] and results[0] == results[1]
    else:
        assert sorted(statuses) == [200, 409], statuses
    return results[statuses.index(200)]


def complete_step(client, course, step):
    quiz = step["quiz"]
    payload = {"projectSlug": course["slug"], "version": course["version"],
               "questionId": quiz["id"], "submissionKey": str(uuid4())}
    field = "choiceIndex" if quiz["kind"] == "choice" else "answer"
    payload[field] = quiz["answer"]
    result = client.request("POST", "/api/quiz-attempts", payload)
    assert result["correct"] and client.request("POST", "/api/quiz-attempts", payload) == result
    return result["progress"]


def publish_revision(directory, form, projects, selected):
    copytree("content", directory, dirs_exist_ok=True)
    path = directory / "manifest.json"
    manifest = read(path)
    new_form = deepcopy(form)
    new_form["version"] = int(query("SELECT MAX(version) FROM placement_forms")[0]) + 1
    new_course = deepcopy(selected)
    new_course["version"] = max(p["version"] for p in projects if p["slug"] == selected["slug"]) + 1
    new_course["steps"][0]["hint"] += " (revision test)"
    for band in new_form["bands"]:
        if (band["projectSlug"], band["projectVersion"]) == (selected["slug"], selected["version"]):
            band["projectVersion"] = new_course["version"]
    write(directory / manifest["placementForm"], new_form)
    for filename, doc in zip(manifest["projects"], projects, strict=True):
        if (doc["slug"], doc["version"]) == (selected["slug"], selected["version"]):
            write(directory / filename, new_course)
    for candidates in manifest["candidates"].values():
        for candidate in candidates:
            if (candidate["projectSlug"], candidate["projectVersion"]) == (selected["slug"], selected["version"]):
                candidate["projectVersion"] = new_course["version"]
    # Copy the stable concept links for a project authored before conceptId existed.
    registry = read(directory / manifest["concepts"])
    for mapping in list(registry["legacyMappings"]):
        if (mapping["projectSlug"], mapping["projectVersion"]) == (selected["slug"], selected["version"]):
            registry["legacyMappings"].append({**mapping, "projectVersion": new_course["version"]})
    write(directory / manifest["concepts"], registry)
    write(path, manifest)
    provision(os.environ["DEMO_TEST_PASSWORD"], path)
    return new_form, new_course


def run():
    require_test_project()
    root = Path("content")
    manifest = read(root / "manifest.json")
    form = read(root / manifest["placementForm"])
    projects = [read(root / f) for f in manifest["projects"]]
    catalog = {(p["slug"], p["version"]): p for p in projects}
    port = int(subprocess.check_output(["docker", "compose", "port", "web", "8000"], text=True).rsplit(":", 1)[1])
    bands = sorted(form["bands"], key=lambda b: b["minScore"])
    max_score = len(form["questions"])
    edges = {0, max_score} | {b["minScore"] for b in bands} | {b["minScore"] - 1 for b in bands[1:]}
    for score in sorted(edges):
        client, credentials = register(port)
        public = client.request("GET", "/api/placement")
        assert public["version"] == form["version"] and all("correctIndex" not in q for q in public["questions"])
        body = submit_body(form, score)
        if score == 0:
            body["answers"] = dict.fromkeys(body["answers"], -1)
        other = Client(port)
        other.request("POST", "/api/auth/login", credentials)
        result = submit_race([client, other], body, same_key=score != max_score)
        band = max((b for b in bands if b["minScore"] <= score), key=lambda b: b["minScore"])
        assert result == {"score": score, "maxScore": max_score, "level": band["level"],
                          "projectSlug": band["projectSlug"], "projectVersion": band["projectVersion"],
                          "formVersion": form["version"]}
        course = catalog[(band["projectSlug"], band["projectVersion"])]
        path = "/api/projects/" + course["slug"]
        assert client.request("GET", path)["version"] == course["version"]
        for step in course["steps"]:
            public_step = client.request("GET", path)
            assert public_step["step"]["id"] == step["id"] and "answer" not in public_step["quiz"]
            progress = complete_step(client, course, step)
        assert progress == {"score": 100, "completed": len(course["steps"]), "total": len(course["steps"])}

    # A publisher releases a revised project between the learner's two sessions.
    target = next(b for b in bands if b["level"] == "basic")
    old_course = catalog[target["projectSlug"], target["projectVersion"]]
    path = "/api/projects/" + old_course["slug"]
    first, credentials = register(port)
    body = submit_body(form, target["minScore"])
    original = first.request("POST", PLACEMENT, body)
    saved = complete_step(first, old_course, old_course["steps"][0])
    before = first.request("GET", path)
    first.request("POST", "/api/auth/logout", {}, status=204)
    delayed, _ = register(port)
    assert delayed.request("GET", "/api/placement")["version"] == form["version"]
    try:
        with TemporaryDirectory() as tmp:
            new_form, new_course = publish_revision(Path(tmp), form, projects, old_course)
            returning = Client(port)
            returning.request("POST", "/api/auth/login", credentials)
            after = returning.request("GET", path)
            assert after["version"] == old_course["version"] and after["progress"] == saved
            assert before["step"]["id"] == after["step"]["id"]
            assert returning.request("POST", PLACEMENT, body) == original
            assert delayed.request("GET", "/api/placement")["version"] == form["version"]
            assert delayed.request("POST", PLACEMENT, submit_body(form, target["minScore"]))["projectVersion"] == old_course["version"]
            new, _ = register(port)
            new.request("POST", PLACEMENT, submit_body(form, target["minScore"]), status=409)
            assert new.request("GET", "/api/placement")["version"] == new_form["version"]
            assigned = new.request("POST", PLACEMENT, submit_body(new_form, target["minScore"]))
            assert assigned["projectVersion"] == new_course["version"] and new.request("GET", path)["progress"]["completed"] == 0
    finally:
        provision(os.environ["DEMO_TEST_PASSWORD"])
    print("Signup, all placement band edges, concurrent submissions, quizzes and version-pinned resume passed.")


if __name__ == "__main__":
    run()
