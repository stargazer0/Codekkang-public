"""Real cookie sessions, concurrent daily actions and moderation on disposable MariaDB."""
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

from backend.tests.check_demo_migration import query, require_test_project
from backend.tests.demo_flow import Client
from backend.tests.explanation_flow import web_port
from backend.tests.placement_flow import register


def run():
    require_test_project()
    port = web_port()
    student, credentials = register(port)
    second = Client(port)
    second.request("POST", "/api/auth/login", credentials)
    uid = student.request("GET", "/api/user/me")["id"]
    student.request("GET", "/api/admin/users", status=403)
    chosen = student.request("POST", "/api/user/level", {"source": "placement_skip", "level": 2})
    assert chosen["user"]["project_slug"] and chosen["user"]["placement_done"]
    assert second.request("GET", "/api/user/me")["skill_level"] == 2
    assert second.request("GET", "/api/recommendations/next")["initialLevel"] == "basic"
    day = student.request("GET", "/api/daily")

    def submit(client):
        item = day["items"][0]
        result = client.request("POST", "/api/daily/answer", {
            "idx": item["idx"], "choice": 0, "date": day["date"], "revision": item["revision"]
        }, status=(200, 400))
        return result.get("attendance", {}).get("rewards", {}).get("exp", 0)

    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(submit, [student, second])) == [0, 25]
    for idx in (1, 2):
        student.request("POST", "/api/daily/answer", {"idx": idx, "choice": 0})
    assert second.request("GET", "/api/home")["daily"]["completed"]
    assert second.request("GET", "/api/user/me")["exp"] == 55
    student.request("POST", "/api/quests/claim", {}, status=400)
    design = student.request("GET", "/api/design")[0]
    path = "/api/design/" + design["id"]
    doc = student.request("GET", path)
    body = {"choices": [0]*len(doc["decisions"]), "flow": [b["id"] for b in doc["flow"]["blocks"]]}
    first = student.request("POST", path + "/grade", body)
    assert first["streak_update"]["streak"] == 1
    assert "streak_update" not in second.request("POST", path + "/grade", body)
    before = first["user"]["exp"]
    chest = second.request("POST", "/api/quests/claim", {})
    assert chest["user"]["exp"] == before + 20
    student.request("POST", "/api/quests/claim", {}, status=400)
    assert student.request("GET", "/api/room")["quests"]["claimed"]
    assert student.request("GET", "/api/league")["me"]["weekly_exp"] == before + 20
    for n in (1, 2, 1):
        hint = student.request("POST", "/api/hints/unlock", {"scope": "task", "target_id": "t_algo_min", "level": n})
        assert hint["hint"]["level"] == n
    for level in (1, 2, 3):
        project = student.request("POST", "/api/projects/generate", {"level": level})["project_id"]
        assert student.request("GET", "/api/trial/" + project)["level"] == level
        student.request("POST", f"/api/projects/{project}/step", {"step": "brief"})
        topic_url = f"/api/trial/{project}/topic"
        if level != 3:
            student.request("POST", topic_url, {}, status=422)
    challenge = student.request("POST", topic_url, {})
    assert challenge["hints"] == ["같은 사람을 한 번만 세세요.", "집합을 활용해 보세요.", "집합의 크기를 구하세요."]
    assert second.request("POST", topic_url, {}) == challenge
    assert second.request("GET", "/api/trial/" + project)["topic"]["challenge"] == challenge
    assert student.request("GET", "/api/coach/recommend")["overall"] is not None

    admin, _ = register(port)
    actor = admin.request("GET", "/api/user/me")["id"]
    query(f"UPDATE users SET role='admin' WHERE id={int(actor)}")
    path = f"/api/admin/users/{uid}"
    assert admin.request("GET", path)["skill"] == "중"
    assert admin.request("GET", "/api/admin/stats")["summary"]["active_today"] >= 1
    admin.request("POST", f"/api/admin/users/{actor}/admin", {"is_admin": False}, status=400)
    admin.request("POST", path+"/suspend", {"days": 1, "reason": "CI"})
    second.request("GET", "/api/user/me", status=401)
    student.request("POST", "/api/auth/login", credentials, status=403)
    admin.request("POST", path+"/unsuspend", {})
    student.request("POST", "/api/auth/login", credentials)
    assert student.request("GET", "/api/room")["user"]["streak"] == 1
    for kind in ("placement", "concepts", "quiz", "rubrics"):
        assert admin.request("GET", "/api/admin/content/" + kind)
    # Newly issued forms include edits, existing drafts and licensed source questions stay intact.
    draft, _ = register(port)
    old = draft.request("GET", "/api/placement")
    path = "/api/admin/content/placement"
    item = {"level": "하", "question": "CI example", "code": "", "options": ["A", "B", "C"], "answer": 2}
    key = admin.request("POST", path, item)["id"]
    try:
        assert draft.request("GET", "/api/placement") == old
        late, _ = register(port)
        issued = late.request("GET", "/api/placement")
        assert any(q["id"] == key and "correctIndex" not in q for q in issued["questions"])
        admin.request("PUT", path + "/" + key, {**item, "answer": 1})
        answers = {q["id"]: 2 if q["id"] == key else -1 for q in issued["questions"]}
        outcome = late.request("POST", "/api/placement/attempts", {
            "answers": answers, "version": issued["version"], "submissionKey": str(uuid4())
        })
        assert outcome["score"] == 1
    finally:
        admin.request("DELETE", path + "/" + key, {})
    assert len(admin.request("GET", "/api/admin/audit-logs")) >= 5
    print("Verified concurrent attendance, quests, levels, trials, moderation and pinned placement edits.")


if __name__ == "__main__":
    run()
