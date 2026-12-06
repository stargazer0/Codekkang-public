"""Verify M4 over HTTP using a data-only catalog on the disposable Compose DB."""

from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from uuid import uuid4

from backend.tests.check_demo_migration import provision, query, require_test_project
from backend.tests.demo_flow import Client
from backend.tests.placement_flow import complete_step, register, submit_body, write


def fixture(directory):
    topic, other = "ci-map", "ci-length"
    write(directory / "terms.json", {
        "concepts": [{"id": term, "title": term, "description": term} for term in (topic, other)],
        "legacyMappings": [],
    })
    levels = ["beginner", "basic", "intermediate"]
    bands = []
    pools = {level: [] for level in levels}
    files = []
    for slug, level, concepts in [
        ("ci-easy", "beginner", [other]), ("ci-core", "basic", [topic, topic, other, other]),
        ("ci-next", "intermediate", [other]), ("ci-practice", "basic", [topic]),
    ]:
        steps = []
        for i, concept in enumerate(concepts):
            step_id = f"item-{i}"
            steps.append({"id": step_id, "title": step_id, "conceptId": concept, "concept": concept,
                          "hint": "test hint", "code": "print(1)", "quiz": {
                              "id": step_id, "kind": "choice", "prompt": "Output?", "choices": ["1", "0"], "answer": 0}})
        course = {"slug": slug, "version": 1, "title": slug, "isSample": True, "steps": steps}
        if slug in {"ci-easy", "ci-practice"}:
            course["nextLevel"] = "BEGINNER"
            steps[0]["code"] = "print(___)"
            steps[0]["quiz"] = {"id": "item-0", "kind": "blank", "prompt": "Fill in 1.", "answer": "1"}
        files.append(slug + ".json")
        write(directory / files[-1], course)
        ref = {"projectSlug": slug, "projectVersion": 1}
        pools[level].append(ref)
        if slug != "ci-practice":
            bands.append({"minScore": levels.index(level), "level": level, **ref})
        if slug == "ci-core":
            starting_course = course
    form = {"version": int(query("SELECT MAX(version) FROM placement_forms")[0]) + 1,
            "title": "CI placement", "isSample": True, "bands": bands,
            "questions": [{"id": q, "prompt": q, "choices": ["1", "0"], "correctIndex": 0} for q in ("one", "two")]}
    write(directory / "form.json", form)
    manifest = directory / "manifest.json"
    write(manifest, {"placementForm": "form.json", "concepts": "terms.json", "projects": files[:3],
                     "practiceProjects": files[3:], "candidates": pools})
    provision(os.environ["DEMO_TEST_PASSWORD"], manifest)
    return form, starting_course


def exercise(port, form, course, *, misses):
    client, credentials = register(port)
    client.request("POST", "/api/placement/attempts", submit_body(form, 1))
    rec = "/api/recommendations/next"
    start = "/api/recommendations/start"
    assert client.request("GET", rec)["action"] == "continue"
    assert client.request("GET", "/api/review") == {"groups": []}
    assert client.request("GET", "/api/vocabulary") == {"items": []}
    client.request("GET", "/api/projects/ci-practice?version=1", status=404)
    steps = course["steps"]
    for i, step in enumerate(steps):
        if misses and i < 2:
            payload = {"projectSlug": course["slug"], "version": 1, "questionId": step["quiz"]["id"],
                       "choiceIndex": 1, "submissionKey": str(uuid4())}
            result = client.request("POST", "/api/quiz-attempts", payload)
            assert not result["correct"] and client.request("POST", "/api/quiz-attempts", payload) == result
        progress = complete_step(client, course, step)
    assert progress == {"score": 100, "completed": 4, "total": 4}
    decision = client.request("GET", rec)
    assert client.request("GET", rec) == decision
    assert decision["evidence"]["firstCorrect"] == (2 if misses else 4)
    assert decision["reason"] and decision["rulesVersion"]
    if misses:
        groups = client.request("GET", "/api/review")["groups"]
        assert len(groups) == 1 and groups[0]["wrongCount"] == 2
        assert all(item["recovered"] and item["submittedAnswer"] == "0" for item in groups[0]["items"])
        word = groups[0]["concept"]
        path = "/api/vocabulary/" + word["id"]
        assert client.request("PUT", path, {}) == client.request("PUT", path, {}) == word
    assert decision["projectSlug"] == ("ci-practice" if misses else "ci-easy")
    assert decision["nextLevel"] == "BEGINNER" and decision["assessment"] is None
    local_cookie = Client(port)
    local_cookie.request("POST", "/api/auth/login", credentials)
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda session: session.request("POST", start, {"decisionKey": decision["decisionKey"]}),
                                [client, local_cookie]))
    assert results[0] == results[1] == {"projectSlug": decision["projectSlug"], "projectVersion": 1}
    client.request("POST", "/api/auth/logout", {}, status=204)
    client = Client(port)
    assert client.request("POST", "/api/auth/login", credentials)["projectSlug"] == decision["projectSlug"]
    old = client.request("GET", "/api/projects/ci-core?version=1&stepId=item-0")
    assert old["step"]["id"] == "item-0" and old["progress"] == progress
    assert client.request("GET", "/api/my-projects/previous") == [{"title": "ci-core", "slug": "ci-core", "version": 1}]
    assert len(client.request("GET", "/api/vocabulary")["items"]) == int(misses)
    return decision


def run():
    require_test_project()
    binding = subprocess.check_output(["docker", "compose", "port", "web", "8000"], text=True)
    port = int(binding.rsplit(":", 1)[1])
    if query("SELECT id FROM users WHERE username='v3_learner'"):
        returning = Client(port)
        returning.request("POST", "/api/auth/login", {"username": "v3_learner", "password": os.environ["DEMO_TEST_PASSWORD"]})
        old = returning.request("GET", "/api/projects/sample-market-list")
        assert old["version"] == 2 and old["progress"]["completed"] == 1
        miss = returning.request("GET", "/api/review")["groups"][0]["items"][0]
        assert miss["submittedAnswer"] == "add" and miss["attemptedAt"] is None and miss["recovered"]
        assert returning.request("GET", "/api/recommendations/next")["evidence"]["recentQuestions"] == 0
    with TemporaryDirectory() as tmp:
        try:
            form, course = fixture(Path(tmp))
            weak = exercise(port, form, course, misses=True)
            strong = exercise(port, form, course, misses=False)
            assert weak["reason"] != strong["reason"] and weak["reasonCode"] == "practice_concept"
            assert strong["reasonCode"] == "default_beginner"
        finally:
            provision(os.environ["DEMO_TEST_PASSWORD"])
    print("Equal scores, distinct recommendations, saved words, grouped review and pinned project replay verified.")


if __name__ == "__main__":
    run()
