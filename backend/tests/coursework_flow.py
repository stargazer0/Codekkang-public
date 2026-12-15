"""Verify persisted coding exercises against the disposable Compose AI stub."""

from concurrent.futures import ThreadPoolExecutor
import subprocess
from time import monotonic, sleep
from uuid import UUID, uuid4

from backend.tests.check_demo_migration import query, require_test_project
from backend.tests.demo_flow import Client
from backend.tests.explanation_flow import web_port
from backend.tests.placement_flow import register


BASE = "/api/coursework"
PARTIAL = "def total(minutes):\n    return 0"
CORRECT = "def total(minutes):\n    return sum(minutes)"


def check_focus_preferences(port):
    path = BASE + "/focus-concepts"
    learner, credentials = register(port)
    other, _ = register(port)
    initial = learner.request("GET", path)
    assert not initial["initialized"] and initial["concepts"] == []
    selected = initial["basic_concepts"][-2:][::-1]
    body = {"learner_id": initial["learner_id"], "concepts": selected}
    other.request("PUT", path, body, status=409)
    saved = learner.request("PUT", path, body)
    assert saved["initialized"] and saved["concepts"] == selected
    assert learner.request("GET", BASE + "/concepts")["concepts"][:2] == selected
    new_session = Client(port)
    new_session.request("POST", "/api/auth/login", credentials)
    assert new_session.request("GET", path) == saved
    cleared = new_session.request("PUT", path, {**body, "concepts": []})
    assert cleared["initialized"] and cleared["concepts"] == []
    assert learner.request("GET", path) == cleared
    assert not other.request("GET", path)["initialized"]


def check_interrupted_requests(student, credentials, previous, manual_concept):
    # A dead generation worker left an unpublished reservation after the prior grade.
    key, previous_id = uuid4(), UUID(previous["assignment"]["id"])
    query(f"""
        INSERT INTO coursework_assignments(id,user_id,generation_token,lease_until)
        SELECT '{key}',user_id,UUID(),UTC_TIMESTAMP(6) + INTERVAL 1 MINUTE
        FROM coursework_assignments WHERE id='{previous_id}'
    """)
    selection = {"concept": manual_concept}
    student.request("POST", BASE + "/generate", selection, status=409)
    assert student.request("GET", BASE + "/current") == previous
    query(f"UPDATE coursework_assignments SET lease_until=UTC_TIMESTAMP(6) WHERE id='{key}'")
    generated = student.request("POST", BASE + "/generate", selection)
    assert generated["assignment"]["id"] == str(key) and generated["assignment"]["concept"] == manual_concept
    assert generated["assignment"]["concept"] != previous["assignment"]["concept"]
    assert student.request("POST", BASE + "/generate", selection) == generated

    second = Client(student.port)
    second.request("POST", "/api/auth/login", credentials)
    path = f"{BASE}/{key}/submit"
    body = {"code": CORRECT + f"\n# M6_EXPIRED {key}"}
    with ThreadPoolExecutor(max_workers=1) as pool:
        original = pool.submit(student.request, "POST", path, body, status=409)
        deadline = monotonic() + 4
        while second.request("GET", BASE + "/current")["assignment"]["status"] != "grading":
            assert monotonic() < deadline, "The first grading claim was never visible"
            sleep(.05)
        assert second.request("POST", path, body)["assignment"]["status"] == "grading"
        second.request("POST", path, {"code": PARTIAL}, status=409)
        query(f"UPDATE coursework_submissions SET lease_until=UTC_TIMESTAMP(6) WHERE assignment_id='{key}'")
        assert second.request("GET", BASE + "/current")["assignment"]["status"] == "retryable"
        saved = second.request("POST", path, body)
        original.result()
    assert saved["assignment"]["grade"]["score"] == 100 and saved["assignment"]["concept"] == manual_concept
    assert student.request("GET", BASE + "/current") == saved
    assert query(f"SELECT COUNT(*) FROM coursework_submissions WHERE assignment_id='{key}'") == ["1"]


def run():
    require_test_project()
    # Fail before creating an account or sending code if someone omitted the test override.
    subprocess.run(["docker", "compose", "exec", "-T", "web", "python", "-c",
                    "import os; assert os.environ.get('COURSEWORK_AI_ENDPOINT') == 'http://ai-test:8080/ai'"
                    " and not os.environ.get('COURSEWORK_AI_UDS')"], check=True)
    port = web_port()
    check_focus_preferences(port)
    anonymous = Client(port)
    anonymous.request("GET", BASE + "/current", status=401)
    anonymous.request("GET", BASE + "/concepts", status=401)
    auto = {"concept": "auto"}
    anonymous.request("POST", BASE + "/generate", auto, status=401)
    student, credentials = register(port)
    assert student.request("GET", BASE + "/current") == {"assignment": None}
    catalog = student.request("GET", BASE + "/concepts")["concepts"]
    saved_terms = {student.request("PUT", "/api/vocabulary/" + key, {})["term"]
                   for key in ("accumulation", "arithmetic")}
    concepts = student.request("GET", BASE + "/concepts")["concepts"]
    assert len(concepts) == 2 and set(concepts) == saved_terms and saved_terms < set(catalog)
    outside_vocabulary = next(title for title in catalog if title not in concepts)
    student.request("POST", BASE + "/generate", {}, status=422)
    student.request("POST", BASE + "/generate", {"concept": outside_vocabulary}, status=422)
    assert student.request("GET", BASE + "/current") == {"assignment": None}
    task = student.request("POST", BASE + "/generate", auto)["assignment"]
    assert task["status"] == "ready" and task["grade"] is None and task["submission_code"] is None
    assert task["concept"] == concepts[0]
    assert task["hints"] == ["입력 목록에서 처리할 값을 먼저 찾아보세요."]
    assert task["signature"] == "def total(minutes):" and "sum(" not in task["starter_code"]
    assert {"solution", "tests", "rubric"}.isdisjoint(task)
    assert student.request("POST", BASE + "/generate", auto) == {"assignment": task}
    assert student.request("POST", BASE + "/generate", {"concept": task["concept"]}) == {"assignment": task}
    student.request("POST", BASE + "/generate", {"concept": concepts[1]}, status=409)
    key = UUID(task["id"])
    submit = f"{BASE}/{key}/submit"
    anonymous.request("POST", submit, {"code": CORRECT}, status=401)
    outsider, _ = register(port)
    assert outsider.request("GET", BASE + "/current") == {"assignment": None}
    assert outsider.request("GET", BASE + "/concepts")["concepts"] == catalog
    outsider.request("POST", submit, {"code": CORRECT}, status=404)

    wrong = PARTIAL + f"\n# M_GRADE_REPAIR {key}"
    for code, passed, verdict in [(wrong, 1, "오류"), (CORRECT, 3, "정답")]:
        latest = student.request("POST", submit, {"code": code})
        saved = latest["assignment"]
        assert saved["id"] == str(key) and saved["status"] == "graded" and saved["submission_code"] == code
        assert {k: saved["grade"][k] for k in ("score", "verdict", "feedback")} == {"score": 100 * passed // 3, "verdict": verdict,
                                  "feedback": f"테스트 3개 중 {passed}개 통과 (시험용 채점)."}
        assert sum(r["points"] for r in saved["grade"]["criteria"]) == saved["grade"]["score"]
        assert not {"fixed_code", "metadata", "run_result"} & saved["grade"].keys()
        assert student.request("GET", BASE + "/current") == latest
        if code == wrong:
            assert student.request("POST", submit, {"code": wrong}) == latest
            student.request("POST", "/api/auth/logout", {}, status=204)
            student = Client(port)
            student.request("POST", "/api/auth/login", credentials)
            assert student.request("GET", BASE + "/current") == latest

    sql = f"""
        SELECT JSON_UNQUOTE(JSON_EXTRACT(grade_json,'$.metadata.request_id')),
               JSON_UNQUOTE(JSON_EXTRACT(grade_json,'$.metadata.model')),
               JSON_EXTRACT(grade_json,'$.run_result.passed'), JSON_EXTRACT(grade_json,'$.run_result.total'),
               JSON_EXTRACT(grade_json,'$.metadata.grade_attempts')
        FROM coursework_submissions WHERE assignment_id='{key}' ORDER BY code_hash
    """
    stored = [line.split("\t") for line in query(sql)]
    assert sorted(row[1:] for row in stored) == [
        ["coursework-ci-stub", "1", "3", "2"], ["coursework-ci-stub", "3", "3", "1"]]
    assert len({UUID(row[0]) for row in stored}) == 2
    failures = query(f"""
        SELECT f.request_id FROM ai_failures f
        JOIN coursework_submissions s USING(assignment_id, code_hash)
        WHERE f.assignment_id='{key}' AND f.purpose='coursework_grade'
          AND f.reason='grade: invalid_response' AND f.attempt=1
    """)
    assert len(failures) == 1 and UUID(failures[0]) not in {UUID(row[0]) for row in stored}
    assert student.request("POST", submit, {"code": CORRECT}) == latest
    assert [line.split("\t") for line in query(sql)] == stored
    student.request("POST", "/api/auth/logout", {}, status=204)
    student.request("GET", BASE + "/current", status=401)
    returning = Client(port)
    returning.request("POST", "/api/auth/login", credentials)
    assert returning.request("GET", BASE + "/current") == latest
    assert returning.request("GET", BASE + "/concepts")["concepts"] == concepts
    assert outsider.request("GET", BASE + "/current") == {"assignment": None}
    check_interrupted_requests(returning, credentials, latest, concepts[1])
    print("Coursework CI stub: auto/manual vocabulary, 1/3 and 3/3, replay, re-login and lease recovery passed.")


if __name__ == "__main__":
    run()
