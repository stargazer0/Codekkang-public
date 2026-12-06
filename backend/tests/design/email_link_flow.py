"""Verify the account bridge using a real MariaDB transaction and isolated STARTTLS mailbox."""

import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
from time import monotonic, sleep

from backend.tests.check_demo_migration import query, require_test_project
from backend.tests.demo_flow import Client, COMPLETE, PROJECT, attempt
from backend.tests.explanation_flow import web_port
from backend.tests.placement_flow import register


LINK = "/api/account/email-link"
ADDRESS = "learner@example.test"


def mailbox(path):
    result = subprocess.check_output([
        "docker", "compose", "exec", "-T", "smtp-test", "wget", "-q", "-O", "-",
        "http://127.0.0.1:8025/api/v1/" + path,
    ])
    return json.loads(result)


def request_token(client, email, password):
    previous = {message["ID"] for message in (mailbox("messages")["messages"] or [])}
    client.request("POST", LINK + "/request", {"email": email, "password": password}, status=202)
    deadline = monotonic() + 10
    while monotonic() < deadline:
        for summary in mailbox("messages")["messages"] or []:
            if summary["ID"] in previous or not any(item["Address"] == email for item in summary["To"]):
                continue
            message = mailbox("message/" + summary["ID"])
            match = re.search(r"https://learning\.example\.test/#verify-email=([A-Za-z0-9_-]{43})(?![A-Za-z0-9_-])", message["Text"])
            assert match, "Received email is missing its verification link."
            return match[1]
        sleep(0.15)
    raise AssertionError("The capture mailbox did not receive the verification email.")


def run():
    require_test_project()
    # Check the private SMTP capture exists before asking the web service to send any mail.
    mailbox("messages")
    config = subprocess.check_output(["docker", "compose", "exec", "-T", "web", "printenv", "SMTP_HOST"])
    assert config.strip() == b"smtp-test"
    migrations = Path("backend/migrations/design")
    if query("SELECT COUNT(*) FROM information_schema.SCHEMATA WHERE SCHEMA_NAME = 'codegang'") == ["0"]:
        query("CREATE DATABASE codegang CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci; USE codegang;\n"
              + (migrations / "schema.sql").read_text(encoding="utf-8"))
    query((migrations / "email_link_writer.sql").read_text(encoding="utf-8"))
    assert query("""
        SELECT COLUMN_NAME, PRIVILEGE_TYPE FROM information_schema.COLUMN_PRIVILEGES
        WHERE TABLE_SCHEMA='codegang' AND TABLE_NAME='users' ORDER BY COLUMN_NAME
    """, app_user=True) == ["email\tINSERT", "nickname\tINSERT"]

    port = web_port()
    demo = Client(port)
    demo.login()
    if demo.request("GET", PROJECT)["progress"] != COMPLETE:
        demo.request("POST", "/api/quiz-attempts", attempt(1))
    before = demo.request("GET", PROJECT)
    assert before["progress"] == COMPLETE
    assert demo.request("GET", LINK) == {"email": None, "deliveryAvailable": True}
    demo.request("POST", LINK + "/request", {"email": ADDRESS, "password": "incorrect-password"}, status=403)

    password = os.environ["DEMO_TEST_PASSWORD"]
    token = request_token(demo, ADDRESS, password)
    digest = hashlib.sha256(token.encode("ascii")).hexdigest()
    assert query("SELECT token_hash FROM email_link_challenges WHERE user_id=(SELECT id FROM users WHERE username='demo')") == [digest]
    demo.request("POST", LINK + "/request", {"email": ADDRESS, "password": password}, status=429)
    other, account = register(port)
    other.request("POST", LINK + "/confirm", {"token": token}, status=400)
    demo.request("POST", "/api/auth/logout", {}, status=204)
    demo.request("POST", LINK + "/confirm", {"token": token}, status=401)

    verified = Client(port)
    verified.login()
    verified.request("POST", LINK + "/confirm", {"token": token})
    verified.request("POST", LINK + "/confirm", {"token": token}, status=400)
    verified.request("POST", "/api/auth/logout", {}, status=204)
    returning = Client(port)
    returning.login()
    assert returning.request("GET", LINK)["email"] == ADDRESS
    assert returning.request("GET", PROJECT) == before

    expired = request_token(other, "expired@example.test", account["password"])
    query("""
        UPDATE email_link_challenges SET requested_at=UTC_TIMESTAMP(6)-INTERVAL 1 HOUR,
            expires_at=UTC_TIMESTAMP(6)-INTERVAL 1 MINUTE WHERE email='expired@example.test'
    """)
    other.request("POST", LINK + "/confirm", {"token": expired}, status=400)
    duplicate = request_token(other, ADDRESS, account["password"])
    other.request("POST", LINK + "/confirm", {"token": duplicate}, status=409)
    assert other.request("GET", LINK)["email"] is None
    assert query("""
        SELECT u.username, d.nickname, d.email, d.level IS NULL FROM account_email_links l
        JOIN users u ON u.id=l.user_id JOIN codegang.users d ON d.user_id=l.codegang_user_id AND d.email=l.email
    """) == ["demo\tdemo\tlearner@example.test\t1"]
    returning.request("POST", "/api/auth/logout", {}, status=204)
    other.request("POST", "/api/auth/logout", {}, status=204)
    print("STARTTLS test inbox: verified email, expired/wrong-owner/replayed tokens and email collision checked.")
    print(f"New login before and after linking: {before['slug']} v{before['version']}, "
          f"score {before['progress']['score']}, progress {before['progress']['completed']}/{before['progress']['total']}.")


if __name__ == "__main__":
    run()
