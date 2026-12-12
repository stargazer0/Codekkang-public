"""Exercise real HTTP, MariaDB, inference latency and grading recovery."""
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPException
from pathlib import Path
import subprocess
from time import monotonic, sleep
from urllib.parse import urlencode
from uuid import UUID, uuid4

from backend.tests.check_demo_migration import query, require_test_project
from backend.tests.demo_flow import Client
from backend.tests.placement_flow import read, register, submit_body


PATH = "/api/explanation-attempts"


def learner(port):
    directory = Path("content")
    manifest = read(directory / "manifest.json")
    form = read(directory / manifest["placementForm"])
    client, credentials = register(port)
    assignment = client.request("POST", "/api/placement/attempts", submit_body(form, 0))
    project = client.request("GET", "/api/projects/" + assignment["projectSlug"])
    task = project["explanation"]
    assert task and "rubric" not in task
    body = {"projectSlug": project["slug"], "version": project["version"], "questionId": task["id"]}
    return client, credentials, body, task["maxScore"]


def wait_for_grading(client, body):
    until = monotonic() + 1.75
    ref = {k: body[k] for k in ("projectSlug", "version", "questionId")}
    while monotonic() < until:
        attempt = client.request("GET", PATH + "?" + urlencode(ref))
        if attempt and attempt["answer"] == body["answer"] and attempt["status"] == "grading":
            assert attempt["score"] is None
            assert client.request("POST", PATH, body)["id"] == attempt["id"]
            return attempt
        sleep(0.03)
    raise AssertionError("Expected a persisted, in-flight submission")


def run():
    require_test_project()
    port = web_port()
    client, credentials, ref, max_score = learner(port)
    other = Client(port)
    other.request("POST", "/api/auth/login", credentials)
    outsider, _ = register(port)
    hint = client.request("POST", "/api/hints", ref)
    assert hint["source"] == "default" and hint["hint"] and hint["requestId"]
    assert client.request("POST", "/api/hints", ref)["hint"] == hint["hint"]
    for fault in ("TIMEOUT", "JSON", "RANGE", "EXPIRED", "RESTART"):
        body = {**ref, "answer": "가로와 세로 거리의 제곱을 더합니다. M5_" + fault + " " + uuid4().hex,
                "submissionKey": str(uuid4())}
        if fault in {"TIMEOUT", "EXPIRED", "RESTART"}:
            with ThreadPoolExecutor(max_workers=1) as pool:
                original = pool.submit(client.request, "POST", PATH, body)
                sleep(0.18)
                active = wait_for_grading(other, body)
                path = PATH + "/" + active["id"]
                assert other.request("POST", path + "/retry", {})["status"] == "grading"
                if fault == "RESTART":
                    sleep(0.25)
                    subprocess.run(["docker", "compose", "kill", "web"], check=True)
                    try:
                        original.result()
                    except (HTTPException, OSError):
                        pass
                    else:
                        raise AssertionError("The original HTTP call should have been interrupted")
                    subprocess.run(["docker", "compose", "up", "-d", "--wait", "web"], check=True)
                    client.port = other.port = outsider.port = port = web_port()
                    until = monotonic() + 10
                    while monotonic() < until:
                        failed = client.request("GET", path)
                        if failed["status"] == "retryable":
                            break
                        sleep(0.4)
                    failed = client.request("GET", path)
                else:
                    if fault == "EXPIRED":
                        key = UUID(active["id"])
                        query(f"UPDATE explanation_attempts SET lease_until=UTC_TIMESTAMP(6) WHERE id='{key}'")
                    failed = original.result()
        else:
            failed = client.request("POST", PATH, body)
            path = PATH + "/" + failed["id"]
        assert failed["status"] == "retryable" and failed["score"] is None, failed
        assert failed["errorCode"] == {"TIMEOUT": "timeout", "EXPIRED": "interrupted", "RESTART": "interrupted"}.get(
            fault, "invalid_response"
        )
        outsider.request("GET", path, status=404)
        outsider.request("POST", path + "/retry", {}, status=404)
        other.request("POST", PATH, {**body, "answer": "another answer"}, status=409)
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda c: c.request("POST", path + "/retry", {}), [client, other]))
        grade = client.request("GET", path)
        assert all(r["id"] == grade["id"] for r in results)
        assert grade["status"] == "completed" and grade["score"] == grade["maxScore"] == max_score
        assert grade["result"]["model"] == "m5-test-double" and grade["result"]["promptVersion"] == "explanation-v1"
        assert client.request("POST", PATH, body) == client.request("POST", path + "/retry", {}) == grade
        assert query(f"SELECT COUNT(*), SUM(score) FROM explanation_attempts WHERE id='{UUID(grade['id'])}'") == [
            f"1\t{max_score}"
        ]
        print(f"{fault}: one persisted score after retry")
    client.request("POST", "/api/auth/logout", {}, status=204)
    returning = Client(port)
    returning.request("POST", "/api/auth/login", credentials)
    assert returning.request("GET", path) == grade
    print("Saved hint, answer persistence, restart, concurrent retries and re-login verified.")


def web_port():
    binding = subprocess.check_output(["docker", "compose", "port", "web", "8000"], text=True)
    return int(binding.rsplit(":", 1)[1])


if __name__ == "__main__":
    run()
