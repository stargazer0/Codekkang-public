"""Exercise the HTTP learner flow on a disposable, provisioned Compose stack."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from http.client import HTTPConnection
from http.cookies import SimpleCookie
import json
import os
import secrets
import subprocess
from uuid import uuid4

from backend.tests.check_demo_migration import provision, query, require_test_project


PROJECT = "/api/projects/lunch-total"
ATTEMPTS = "/api/quiz-attempts"
EMPTY = {"score": 0, "completed": 0, "total": 1}
COMPLETE = {"score": 100, "completed": 1, "total": 1}


class Client:
    def __init__(self, port):
        self.port = port
        self.cookie = ""

    def request(self, method, path, data=None, *, status=200):
        headers = {"Cookie": self.cookie} if self.cookie else {}
        if method in {"POST", "PUT", "PATCH", "DELETE"}:
            headers.update({"Content-Type": "application/json", "X-Codekkang-Request": "1"})
        with closing(HTTPConnection("127.0.0.1", self.port, timeout=10)) as connection:
            connection.request(method, path, json.dumps(data) if data is not None else None, headers)
            response = connection.getresponse()
            self.last_status = response.status
            accepted = status if isinstance(status, tuple) else (status,)
            assert response.status in accepted, f"{method} {path}: expected {status}, received {response.status}"
            if cookie := response.getheader("Set-Cookie"):
                self.cookie = "; ".join(f"{name}={item.value}" for name, item in SimpleCookie(cookie).items())
            body = response.read()
            return json.loads(body) if body else None

    def login(self, username="demo"):
        result = self.request("POST", "/api/auth/login", {
            "username": username, "password": os.environ["DEMO_TEST_PASSWORD"],
        })
        assert self.cookie
        assert result["username"] == username and result["projectSlug"] == "lunch-total"
        profile = self.request("GET", "/api/auth/me")
        assert profile["username"] == username and profile["projectSlug"] == "lunch-total"


def attempt(index, key=None):
    return {
        "projectSlug": "lunch-total", "version": 1, "questionId": "total",
        "choiceIndex": index, "submissionKey": key or str(uuid4()),
    }


def check_grade(response, *, correct, progress):
    assert response["correct"] is correct, "Unexpected grading result"
    assert response["progress"] == progress, response["progress"]


def attempt_count():
    return int(query("""SELECT COUNT(*) FROM quiz_attempts q JOIN users u ON u.id=q.user_id
                        WHERE u.username IN ('demo','ci_second')""")[0])


def run():
    require_test_project()
    binding = subprocess.check_output(["docker", "compose", "port", "web", "8000"], text=True).strip()
    port = int(binding.rsplit(":", 1)[1])
    student = Client(port)
    student.request("GET", "/api/auth/me", status=401)
    student.request("GET", PROJECT, status=401)
    student.request("POST", "/api/auth/login", {"username": "demo", "password": secrets.token_hex()}, status=401)
    student.login()
    project = student.request("GET", PROJECT)
    assert project["slug"] == "lunch-total" and project["version"] == 1 and project["title"]
    step = project["step"]
    assert all(step[name] for name in ("id", "title", "code", "concept", "hint"))
    quiz = project["quiz"]
    assert quiz["id"] == "total" and quiz["prompt"]
    assert len(quiz["choices"]) >= 2 and all(isinstance(choice, str) for choice in quiz["choices"])
    assert set(quiz).isdisjoint({"correctIndex", "correct_index"})
    assert project["progress"] == EMPTY

    wrong = attempt(0)
    check_grade(student.request("POST", ATTEMPTS, wrong), correct=False, progress=EMPTY)
    check_grade(student.request("POST", ATTEMPTS, wrong), correct=False, progress=EMPTY)
    student.request("POST", ATTEMPTS, dict(wrong, choiceIndex=1), status=409)
    student.request("POST", ATTEMPTS, dict(attempt(1), version=999), status=404)

    # Two independent sessions click the same correct answer with one submission key.
    other_session = Client(port)
    other_session.login()
    right = attempt(1)
    with ThreadPoolExecutor(max_workers=2) as pool:
        responses = list(pool.map(lambda client: client.request("POST", ATTEMPTS, right), [student, other_session]))
    for response in responses:
        check_grade(response, correct=True, progress=COMPLETE)
    check_grade(student.request("POST", ATTEMPTS, wrong), correct=False, progress=EMPTY)
    check_grade(student.request("POST", ATTEMPTS, attempt(0)), correct=False, progress=COMPLETE)
    assert student.request("GET", PROJECT)["progress"] == COMPLETE
    assert attempt_count() == 3, "Retries inserted extra attempts"

    # Seed a second assigned learner only in this test project. Reuse the same key across accounts.
    query("""
        INSERT INTO users (username, password_hash)
            SELECT 'ci_second', password_hash FROM users WHERE username = 'demo';
        INSERT INTO assignments (user_id, project_slug, version)
            SELECT u.id, 'lunch-total', 1 FROM users u WHERE u.username = 'ci_second';
    """)
    second = Client(port)
    second.login("ci_second")
    assert second.request("GET", PROJECT)["progress"] == EMPTY
    check_grade(second.request("POST", ATTEMPTS, dict(right, choiceIndex=0)), correct=False, progress=EMPTY)
    assert attempt_count() == 4, "The second learner's attempt was lost"
    assert student.request("GET", PROJECT)["progress"] == COMPLETE

    stale = Client(port)
    stale.cookie = student.cookie
    assert student.request("POST", "/api/auth/logout", {}, status=204) is None
    stale.request("GET", "/api/auth/me", status=401)
    student.request("GET", PROJECT, status=401)
    provision(secrets.token_urlsafe(32))
    returning = Client(port)
    returning.login()
    assert returning.request("GET", PROJECT)["progress"] == COMPLETE
    assert second.request("GET", PROJECT)["progress"] == EMPTY
    query("""
        UPDATE sessions s JOIN users u ON u.id = s.user_id
        SET s.expires_at = UTC_TIMESTAMP() - INTERVAL 1 SECOND
        WHERE u.username = 'ci_second';
    """)
    second.request("GET", "/api/auth/me", status=401)
    assert returning.request("GET", PROJECT)["progress"] == COMPLETE
    assert attempt_count() == 4
    print("Learner flow passed: concurrent replay, account isolation, logout and persisted progress verified.")


if __name__ == "__main__":
    run()
