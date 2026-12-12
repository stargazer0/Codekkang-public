from contextlib import contextmanager
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from backend.app.main import app


@pytest.fixture
def client():
    with TestClient(app, base_url="https://codekkang.example", follow_redirects=False) as http:
        yield http


def test_missing_provider_settings_preserve_existing_auth(client, monkeypatch):
    monkeypatch.delenv("OAUTH_PUBLIC_ORIGIN", raising=False)
    response = client.get("/api/auth/social/providers")
    assert response.status_code == 200
    assert response.json() == {"providers": []}
    assert client.get("/api/auth/me").status_code == 401


def test_start_requires_same_origin_mutation_header(client):
    response = client.post("/api/auth/social/google/start", json={"intent": "signup"})
    assert response.status_code == 403


def test_callback_without_oauth_cookie_is_rejected(client, monkeypatch):
    from backend.app.api import social_auth

    def no_exchange(*args):
        pytest.fail("Invalid callbacks must be rejected before contacting the provider.")

    provider = SimpleNamespace(origin="https://codekkang.example", subject=no_exchange)
    monkeypatch.setattr(social_auth, "configured_provider", lambda name: provider)
    response = client.get("/api/auth/social/google/callback", params={"code": "code", "state": "a" * 43})
    assert response.status_code == 303
    assert response.headers["location"] == "/?oauthError=invalid"
    assert "no-referrer" in response.headers["referrer-policy"]


def test_link_cannot_start_without_a_session(client, monkeypatch):
    from backend.app.api import social_auth

    provider = SimpleNamespace(origin="https://codekkang.example")
    monkeypatch.setattr(social_auth, "configured_provider", lambda name: provider)
    response = client.post("/api/auth/social/google/start", json={"intent": "link"},
                           headers={"X-Codekkang-Request": "1", "Origin": "https://codekkang.example"})
    assert response.status_code == 401


def test_start_and_callback_bind_state_to_browser_and_consume_it_once(client, monkeypatch):
    from backend.app.api import social_auth

    states = {}

    class Cursor:
        def execute(self, sql, params=None):
            if sql.lstrip().startswith("INSERT INTO social_oauth_flows"):
                digest, browser, provider, intent, session, _ = params
                states[(digest, browser, provider)] = (intent, session)
            elif sql.lstrip().startswith("SELECT intent"):
                self.key = params
                self.row = states.get(params)
            elif sql.strip() == "DELETE FROM social_oauth_flows WHERE state_hash = %s":
                del states[self.key]

        def fetchone(self):
            return self.row

    @contextmanager
    def transaction():
        yield Cursor()

    issued = {}

    def authorize(state, browser):
        issued.update(state=state, browser=browser)
        return "https://accounts.google.com/test"

    def subject(code, state, browser):
        assert issued == {"state": state, "browser": browser}
        return "fixed-subject"

    def finish(name, subject_id, flow, request):
        assert (name, subject_id, flow.intent) == ("google", "fixed-subject", "signup")
        return social_auth._result(done="signup")

    provider = SimpleNamespace(origin="https://codekkang.example", authorization_url=authorize, subject=subject)
    monkeypatch.setattr(social_auth, "configured_provider", lambda name: provider)
    monkeypatch.setattr(social_auth, "transaction", transaction)
    monkeypatch.setattr(social_auth, "_finish", finish)
    response = client.post("/api/auth/social/google/start", json={"intent": "signup"},
                           headers={"X-Codekkang-Request": "1", "Origin": "https://codekkang.example"})
    assert response.status_code == 200
    assert response.json() == {"authorizationUrl": "https://accounts.google.com/test"}
    assert "httponly" in response.headers["set-cookie"].lower()
    assert "secure" in response.headers["set-cookie"].lower()
    path = "/api/auth/social/google/callback"
    query = {"code": "code", "state": issued["state"]}
    with TestClient(app, base_url="https://codekkang.example", follow_redirects=False) as other:
        assert other.get(path, params=query).headers["location"] == "/?oauthError=invalid"
    assert client.get(path, params=query).headers["location"] == "/?oauthDone=signup"
    assert client.get(path, params=query).headers["location"] == "/?oauthError=invalid"
