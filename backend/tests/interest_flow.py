"""Check private projects through the same HTTP entry points as the learning UI."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from backend.app.interest_projects import build_project
from backend.tests.check_demo_migration import query, require_test_project
from backend.tests.demo_flow import Client
from backend.tests.explanation_flow import web_port
from backend.tests.next_level_flow import NEXT, START, relogin
from backend.tests.placement_flow import PLACEMENT, complete_step, read, register, submit_body, submit_race


PREFERENCE = "/api/projects/interest"


def run():
    require_test_project()
    port = web_port()
    root = Path("content")
    form = read(root / read(root / "manifest.json")["placementForm"])
    client, credentials = register(port, interest=" 야구 ")
    client = relogin(client, credentials)
    assert client.request("GET", PREFERENCE) == {"interest": "야구"}
    second_session = Client(port)
    second_session.request("POST", "/api/auth/login", credentials)
    placement = submit_race([client, second_session], submit_body(form, 0), same_key=True)
    assert client.request("GET", PREFERENCE) == {"interest": "야구"}
    slug = placement["projectSlug"]
    path = "/api/projects/" + slug + "?version=1"
    first = client.request("GET", path)
    original = build_project("야구", "BEGINNER", slug, 0)
    assert first["overview"] == original["overview"] and first["nextLevel"] == "BEGINNER"
    assert "answer" not in first["quiz"]
    initial_progress = complete_step(client, original, original["steps"][0])
    assert initial_progress == {"completed": 1, "total": 3, "score": 33}
    client = relogin(client, credentials)
    resumed = client.request("GET", path)
    assert resumed["progress"] == initial_progress and resumed["stepNumber"] == 2

    other, _ = register(port)
    other.request("GET", path, status=404)
    ordinary = other.request("POST", PLACEMENT, submit_body(form, 0))
    assert ordinary["projectSlug"] == form["bands"][0]["projectSlug"]
    assert other.request("GET", PREFERENCE) == {"interest": None}
    remaining = original["steps"][1:]
    for step in remaining:
        complete_step(client, original, step)
    finished = client.request("GET", path)
    preview = client.request("GET", NEXT)
    assert preview["reasonCode"] == "interest_project" and preview["projectTitle"] != original["title"]
    assert client.request("GET", NEXT) == preview
    client.request("PUT", PREFERENCE, {"interest": None})
    client.request("POST", START, {"decisionKey": preview["decisionKey"]}, status=409)
    assert client.request("GET", NEXT)["reasonCode"] != "interest_project"
    client.request("PUT", PREFERENCE, {"interest": "음악"})
    assert client.request("GET", path) == finished
    changed = client.request("GET", NEXT)
    assert changed["projectTitle"] != preview["projectTitle"] and "음악" in changed["projectTitle"]
    body = {"decisionKey": changed["decisionKey"]}
    with ThreadPoolExecutor(max_workers=2) as pool:
        started = list(pool.map(lambda session: session.request("POST", START, body), [client, second_session]))
    assert started[0] == started[1] == {"projectSlug": changed["projectSlug"], "projectVersion": 1}
    client = relogin(client, credentials)
    assert client.request("POST", START, body) == started[0]
    assert client.request("GET", "/api/auth/me")["projectSlug"] == changed["projectSlug"]
    assert client.request("GET", path) == finished
    assert client.request("GET", PREFERENCE) == {"interest": "음악"}
    # The generated username contains only a fixed prefix, underscores and hex digits.
    assert query(f"""SELECT COUNT(*) FROM interest_projects p JOIN users u ON u.id=p.user_id
                     WHERE u.username='{credentials["username"]}'""") == ["2"]
    print("Private project placement, resume, preference change, owner isolation and concurrent starts passed.")


if __name__ == "__main__":
    run()
