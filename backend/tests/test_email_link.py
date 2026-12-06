from contextlib import nullcontext
from hashlib import sha256
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient
from pymysql.err import IntegrityError

from backend.app.api import auth, email_link
from backend.app.main import app


PATH = "/api/account/email-link"
ORIGIN = "https://example.test"
HEADERS = {"Origin": ORIGIN, "X-Codekkang-Request": "1"}
ACCOUNT = (75, "student", "old-project", 3)
EMAIL = "Learner@example.test"
REQUEST = {"email": " Learner@EXAMPLE.TEST ", "password": "current-password"}
TOKEN = "A" * 43


@pytest.fixture
def web():
    with TestClient(app, base_url=ORIGIN) as client:
        client.cookies.set(auth.SESSION_COOKIE, "s" * 43)
        yield client


@pytest.fixture
def cursor(monkeypatch):
    db = Mock()
    monkeypatch.setattr(email_link, "transaction", lambda: nullcontext(db))
    monkeypatch.setattr(email_link.email_sender, "delivery_available", lambda: True)
    return db


def test_status_and_csrf_and_credentials(web, cursor):
    cursor.fetchone.side_effect = [ACCOUNT, (EMAIL,)]
    assert web.get(PATH).json() == {"email": EMAIL, "deliveryAvailable": True}
    assert cursor.execute.call_args.args[1] == (ACCOUNT[0],)
    assert web.post(PATH + "/request", json=REQUEST).status_code == 403
    headers = {**HEADERS, "Origin": "https://other.test"}
    assert web.post(PATH + "/confirm", json={"token": TOKEN}, headers=headers).status_code == 403
    web.cookies.clear()
    assert web.get(PATH).status_code == 401
    assert web.post(PATH + "/request", json=REQUEST, headers=HEADERS).status_code == 401
    assert web.post(PATH + "/confirm", json={"token": TOKEN}, headers=HEADERS).status_code == 401


@pytest.mark.parametrize("invalid", ["bad@example", "a@.test", "a..b@example.test", "display <a@example.test>",
                                     "a@example.test\nBcc: a@b.test", "x"*65 + "@example.test"])
def test_validation_errors_omit_private_inputs(web, cursor, invalid):
    result = web.post(PATH + "/request", json={**REQUEST, "email": invalid}, headers=HEADERS)
    assert result.status_code == 422 and REQUEST["password"] not in result.text
    assert invalid not in result.text
    result = web.post(PATH + "/confirm", json={"token": "PRIVATE-BAD-TOKEN"}, headers=HEADERS)
    assert result.status_code == 422 and "PRIVATE-BAD-TOKEN" not in result.text
    cursor.execute.assert_not_called()


def test_sends_only_after_reauthentication_and_stores_digest(web, cursor, monkeypatch):
    verify = Mock(return_value=True)
    send = Mock()
    monkeypatch.setattr(email_link, "verify_password", verify)
    monkeypatch.setattr(email_link.email_sender, "send_verification", send)
    cursor.fetchone.side_effect = [ACCOUNT, None, ("scrypt-hash",), None]
    response = web.post(PATH + "/request", json=REQUEST, headers=HEADERS)
    assert response.status_code == 202 and response.json() == {"status": "sent"}
    verify.assert_called_once_with(REQUEST["password"], "scrypt-hash")
    recipient, raw = send.call_args.args
    assert recipient == EMAIL and len(raw) == 43
    reserve, insert = cursor.execute.call_args_list[-2:]
    assert reserve.args == ("DELETE FROM email_link_challenges WHERE user_id = %s", (ACCOUNT[0],))
    sql, values = insert.args
    assert "INTERVAL 15 MINUTE" in sql
    assert values == (ACCOUNT[0], EMAIL, sha256(raw.encode("ascii")).hexdigest())
    assert raw not in response.text and raw not in str(cursor.execute.call_args_list)


@pytest.mark.parametrize(("rows", "verified", "status"), [
    ([ACCOUNT, (EMAIL,)], True, 409),
    ([ACCOUNT, None, ("scrypt-hash",)], False, 403),
    ([ACCOUNT, None, ("scrypt-hash",), (1,)], True, 429),
])
def test_stops_before_reserving_or_sending(web, cursor, monkeypatch, rows, verified, status):
    monkeypatch.setattr(email_link, "verify_password", lambda *args: verified)
    send = Mock()
    monkeypatch.setattr(email_link.email_sender, "send_verification", send)
    cursor.fetchone.side_effect = rows
    response = web.post(PATH + "/request", json=REQUEST, headers=HEADERS)
    assert response.status_code == status
    assert all("INSERT" not in call.args[0] for call in cursor.execute.call_args_list)
    send.assert_not_called()


def test_unavailable_delivery_keeps_existing_link_visible(web, cursor, monkeypatch):
    monkeypatch.setattr(email_link.email_sender, "delivery_available", lambda: False)
    cursor.fetchone.side_effect = [ACCOUNT, (EMAIL,), ACCOUNT]
    assert web.get(PATH).json() == {"email": EMAIL, "deliveryAvailable": False}
    assert web.post(PATH + "/request", json=REQUEST, headers=HEADERS).status_code == 503
    assert all("INSERT" not in call.args[0] for call in cursor.execute.call_args_list)


def test_send_failure_expires_only_its_own_challenge_and_retains_cooldown(web, cursor, monkeypatch):
    monkeypatch.setattr(email_link, "verify_password", lambda *args: True)
    send = Mock(side_effect=email_link.email_sender.DeliveryUnavailable())
    monkeypatch.setattr(email_link.email_sender, "send_verification", send)
    cursor.fetchone.side_effect = [ACCOUNT, None, ("scrypt-hash",), None]
    response = web.post(PATH + "/request", json=REQUEST, headers=HEADERS)
    assert response.status_code == 503
    sql, values = cursor.execute.call_args.args
    assert "SET expires_at" in sql and "requested_at" not in sql
    assert values == (ACCOUNT[0], sha256(send.call_args.args[1].encode("ascii")).hexdigest())


def test_confirm_only_creates_target_and_bridge_after_checking_current_owner_and_expiry(web, cursor, monkeypatch):
    monkeypatch.setattr(email_link.email_sender, "delivery_available", lambda: False)
    cursor.fetchone.side_effect = [ACCOUNT, (EMAIL,)]
    cursor.lastrowid = 91
    response = web.post(PATH + "/confirm", json={"token": TOKEN}, headers=HEADERS)
    assert response.status_code == 200 and response.json() == {"email": EMAIL, "deliveryAvailable": False}
    owner, challenge, target, bridge, consume = cursor.execute.call_args_list
    assert "FOR UPDATE" in owner.args[0] and "FOR UPDATE" in challenge.args[0]
    assert challenge.args[1] == (ACCOUNT[0], sha256(TOKEN.encode()).hexdigest())
    assert "expires_at > UTC_TIMESTAMP" in challenge.args[0]
    assert target.args[1] == (EMAIL, ACCOUNT[1])
    assert bridge.args[1] == (ACCOUNT[0], 91, EMAIL)
    assert consume.args[1] == (ACCOUNT[0],)


def test_confirmation_does_not_merge_or_replay(web, cursor):
    cursor.fetchone.side_effect = [ACCOUNT, (EMAIL,), ACCOUNT, None]
    cursor.execute.side_effect = [None, None, IntegrityError(1062, "duplicated identity"), None, None]
    assert web.post(PATH + "/confirm", json={"token": TOKEN}, headers=HEADERS).status_code == 409
    assert web.post(PATH + "/confirm", json={"token": TOKEN}, headers=HEADERS).status_code == 400
    assert all("INSERT INTO account_email_links" not in call.args[0] for call in cursor.execute.call_args_list)
