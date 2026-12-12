"""One learner acceptance run on demo-server after the real department API is ready."""

import argparse
import json
from pathlib import Path
import secrets
import subprocess
from time import sleep
from uuid import UUID, uuid4


def department_model(department):
    import httpx

    health = department.endpoint.removesuffix("/ai") + "/health"
    transport = httpx.HTTPTransport(uds=department.uds) if department.uds else None
    try:
        with httpx.Client(transport=transport, trust_env=False, timeout=8) as client:
            with client.stream("GET", health, headers={"Accept-Encoding": "identity"}) as response:
                response.raise_for_status()
                if response.headers.get("content-encoding", "identity").lower() != "identity":
                    return None
                data = bytearray()
                for chunk in response.iter_raw():
                    if len(data) + len(chunk) > 4096:
                        return None
                    data.extend(chunk)
        state = json.loads(data)
    except (httpx.HTTPError, ValueError):
        return None
    if isinstance(state, dict) and state.get("ok") is True and state.get("fake") is False:
        model = state.get("model")
        if isinstance(model, str) and model:
            return model
    return None


def verify_probe(evidence, expected_count):
    # A deliberately constant answer may be wrong but must execute every case.
    assert evidence["total"] == expected_count >= 3
    assert 0 <= evidence["passed"] <= expected_count
    assert len(evidence["failures"]) == expected_count - evidence["passed"]
    assert all(item["error"] == "AssertionError" for item in evidence["failures"])


def verify_assignment(web, account, selected, titles, model, expected_runner):
    from backend.app.database import transaction

    def post(path, data):
        return web.post("/api/" + path, json=data).raise_for_status()

    generated = post("coursework/generate", {"concept": selected})
    assignment = generated.json()["assignment"]
    concept = assignment["concept"]
    assert concept in titles and (selected == "auto" or concept == selected)
    key = str(UUID(assignment["id"]))
    # An independently authored constant submission exercises the grader at any score.
    constant = "{'probe': 0}.get('probe')" if expected_runner == "cpython-v1" else "0"
    submission = {"code": assignment["signature"] + f"\n    return {constant}"}
    path = f"coursework/{key}/submit"
    result = post(path, submission).json()["assignment"]
    assert result["status"] == "graded" and isinstance(result["grade"]["score"], int)
    assert post(path, submission).json()["assignment"] == result
    post("auth/logout", {})
    web.cookies.clear()
    post("auth/login", account)
    assert web.get("/api/coursework/current").raise_for_status().json()["assignment"] == result
    with transaction() as cursor:
        cursor.execute("""SELECT a.snapshot_json, s.grade_json FROM coursework_assignments a
            JOIN users u ON u.id=a.user_id JOIN coursework_submissions s ON s.assignment_id=a.id
            WHERE u.username=%s AND a.id=%s""", (account["username"], key))
        rows = cursor.fetchall()
        if generated.headers.get("X-Coursework-Source") == "codegang-v1.2":
            cursor.execute("""SELECT t.status,t.score,t.test_result,t.grading_detail
                FROM cw_design_submissions m JOIN codegang.problem_attempts t ON t.attempt_id=m.attempt_id
                WHERE m.assignment_id=%s""", (key,))
            canonical = cursor.fetchall()
        else:
            canonical = None
    assert len(rows) == 1
    snapshot, grade = (json.loads(field) for field in rows[0])
    verify_probe(grade["run_result"], len(snapshot["tests"]))
    runner_version = snapshot.get("runner_version", "legacy")
    if expected_runner is not None:
        assert runner_version == expected_runner
    if canonical is not None:
        assert len(canonical) == 1
        status, score, evidence, detail = canonical[0]
        assert (status, score) == ("GRADED", grade["score"])
        stored = json.loads(evidence)
        assert all(stored[key] == grade["run_result"][key] for key in ("passed", "total"))
        assert json.loads(detail)["metadata"]["request_id"] == grade["metadata"]["request_id"]
    assert grade["score"] == result["grade"]["score"] and snapshot["problem"]["concept"] == concept
    metadata = {**snapshot["metadata"], "grade": grade["metadata"]}
    assert set(metadata) == {"generate", "rubric", "grade"}
    assert all(m["model"] == model for m in metadata.values())
    ids = {k: str(UUID(m["request_id"])) for k, m in metadata.items()}
    assert len(set(ids.values())) == 3
    print(json.dumps({"username": account["username"], "assignment": key, "title": result["title"],
                      "selection": selected, "concept": concept, "score": grade["score"], "verdict": grade["verdict"],
                      "model": grade["metadata"]["model"], "upstream_requests": ids,
                      "test_counts": [grade["run_result"]["passed"], grade["run_result"]["total"]],
                      "stored_rows": len(rows), "runner_version": runner_version,
                      "canonical_db_verified": canonical is not None, "relogin_verified": True}, ensure_ascii=False))


def verify_learner(wait, expected_runner):
    import httpx

    from backend.app.integrations.coursework_ai import CourseworkError, configured_client

    try:
        department = configured_client()
    except CourseworkError:
        raise SystemExit("The web container's coursework connection is not configured.") from None
    model = department_model(department)
    if model is None:
        if not wait:
            raise SystemExit("The configured department endpoint is not ready in real-model mode.")
        print("Waiting for the configured department coursework API.", flush=True)
        while model is None:
            sleep(60)
            model = department_model(department)
    account = {"username": "cw_probe_" + uuid4().hex[:12], "password": secrets.token_urlsafe(24)}
    headers = {"X-Codekkang-Request": "1"}
    # Allow the 450-second isolated generation lease plus response overhead.
    with httpx.Client(base_url="http://127.0.0.1:8000", trust_env=False, timeout=465, headers=headers) as web:
        web.post("/api/auth/register", json=account).raise_for_status()
        titles = web.get("/api/coursework/concepts").raise_for_status().json()["concepts"]
        for selection in ("auto", titles[0]):
            verify_assignment(web, account, selection, titles, model, expected_runner)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wait", action="store_true", help="wait for the configured real coursework service")
    parser.add_argument("--expect-runner", choices=("legacy", "cpython-v1"))
    parser.add_argument("--in-container", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.in_container:
        verify_learner(args.wait, args.expect_runner)
    else:
        command = ["sudo", "-n", "/usr/bin/docker", "exec", "-i", "codekkang-web-1",
                   "python", "-u", "-", "--in-container"]
        if args.wait:
            command.append("--wait")
        if args.expect_runner:
            command.extend(("--expect-runner", args.expect_runner))
        subprocess.run(command, input=Path(__file__).read_bytes(), check=True)
