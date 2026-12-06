"""Exercise the project studio using the Compose database and department test server."""

from pathlib import Path
from uuid import uuid4

from backend.app.interest_projects import build_project
from backend.tests.check_demo_migration import require_test_project
from backend.tests.explanation_flow import web_port
from backend.tests.next_level_flow import relogin
from backend.tests.placement_flow import PLACEMENT, complete_step, read, register, submit_body


STUDIO = "/api/studio"


def run():
    require_test_project()
    port = web_port()
    client, credentials = register(port, interest="야구")
    catalog = Path("content")
    form = read(catalog / read(catalog / "manifest.json")["placementForm"])
    slug = client.request("POST", PLACEMENT, submit_body(form, 0))["projectSlug"]
    course = build_project("야구", "BEGINNER", slug, 0)
    complete_step(client, course, course["steps"][0])
    original_path = "/api/projects/" + slug
    original = client.request("GET", original_path)
    assert original["progress"]["completed"] == 1 and original["progress"]["score"] > 0

    request = {"requestId": str(uuid4())}
    batch = client.request("POST", STUDIO + "/generate", request)
    candidates = batch["projects"]
    assert len(candidates) == 2 and all(p["status"] == "candidate" for p in candidates)
    assert len({p["title"] for p in candidates}) == 2
    assert client.request("POST", STUDIO + "/generate", request) == batch
    goal = next(p for p in candidates if "clean_records(" in p["steps"][0]["starterCode"])
    ranking = next(p for p in candidates if "rank_records(" in p["steps"][0]["starterCode"])
    assert ranking["steps"][0]["examples"][0]["output"] == "[1, 2, 4, 7]"
    path = STUDIO + "/" + goal["id"]
    saved = client.request("POST", path + "/save", {})
    assert saved["status"] == "saved" and saved["completedSteps"] == 0
    client = relogin(client, credentials)
    assert saved in client.request("GET", STUDIO)["projects"]
    assert client.request("GET", original_path) == original
    other, _ = register(port)
    assert other.request("GET", STUDIO)["projects"] == []
    other.request("POST", path + "/start", {}, status=404)

    started = client.request("POST", path + "/start", {})
    assert started["status"] == "active"
    code = [
        "def clean_records(records):\n    result = []\n    for x in records:\n"
        "        if x != -999:\n            result.append(x)\n    return result",
        "def total(minutes):\n    return sum(minutes)",
        "def goal_status(value, target):\n    if value >= target:\n"
        "        return '도달'\n    return '미달'",
    ]
    wrong = client.request("POST", path + "/steps/1/submit",
                           {"code": "def clean_records(records):\n    return []"})
    assert wrong["completedSteps"] == 0 and wrong["steps"][0]["feedback"]
    for number, source in enumerate(code, 1):
        url = f"{path}/steps/{number}/submit"
        result = client.request("POST", url, {"code": source})
        assert result["completedSteps"] == number and result["steps"][number - 1]["passed"]
        assert client.request("POST", url, {"code": source}) == result
        if number == 1:
            client = relogin(client, credentials)
            assert result in client.request("GET", STUDIO)["projects"]
    assert result["status"] == "completed" and result["finalOutput"] == result["previewOutput"]
    client = relogin(client, credentials)
    assert result in client.request("GET", STUDIO)["projects"]
    assert client.request("GET", original_path) == original
    print("Studio candidates, saved shelf, ownership, retries, linked stages and original progress verified.")


if __name__ == "__main__":
    run()
