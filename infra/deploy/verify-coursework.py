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


def verify_assignment(web, account, selected, titles, model):
    from backend.app.database import transaction

    def post(path, data):
        return web.post("/api/" + path, json=data).raise_for_status()

    assignment = post("coursework/generate", {"concept": selected}).json()["assignment"]
    concept = assignment["concept"]
    assert concept in titles and (selected == "auto" or concept == selected)
    key = str(UUID(assignment["id"]))
    # An independently authored constant submission exercises the grader at any score.
    submission = {"code": assignment["signature"] + "\n    return 0"}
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
    assert len(rows) == 1
    snapshot, grade = (json.loads(field) for field in rows[0])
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
                      "stored_rows": len(rows), "relogin_verified": True}, ensure_ascii=False))


def verify_learner(wait):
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
    with httpx.Client(base_url="http://127.0.0.1:8000", trust_env=False, timeout=405, headers=headers) as web:
        web.post("/api/auth/register", json=account).raise_for_status()
        titles = web.get("/api/coursework/concepts").raise_for_status().json()["concepts"]
        for selection in ("auto", titles[0]):
            verify_assignment(web, account, selection, titles, model)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wait", action="store_true", help="wait for the configured real coursework service")
    parser.add_argument("--in-container", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.in_container:
        verify_learner(args.wait)
    else:
        command = ["sudo", "-n", "/usr/bin/docker", "exec", "-i", "codekkang-web-1",
                   "python", "-u", "-", "--in-container"]
        if args.wait:
            command.append("--wait")
        subprocess.run(command, input=Path(__file__).read_bytes(), check=True)
