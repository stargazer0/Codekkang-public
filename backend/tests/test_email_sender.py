import ssl
from unittest.mock import MagicMock

import pytest

from backend.app.integrations import email_sender


@pytest.fixture
def configured(monkeypatch):
    defaults = {"SMTP_HOST": "smtp.example.test", "SMTP_FROM": "sender@example.test",
                "EMAIL_PUBLIC_ORIGIN": "https://learn.example.test", "SMTP_PORT": "",
                "SMTP_USERNAME": "sender", "SMTP_PASSWORD": "fixture", "SMTP_SECURITY": "starttls"}
    for key, value in defaults.items():
        monkeypatch.setenv(key, value)


@pytest.mark.parametrize(("key", "value"), [
    ("SMTP_HOST", ""), ("SMTP_FROM", "two@@example.test"), ("SMTP_PASSWORD", ""),
    ("SMTP_SECURITY", "plain"), ("SMTP_PORT", "0"), ("EMAIL_PUBLIC_ORIGIN", "http://learn.example.test"),
    ("EMAIL_PUBLIC_ORIGIN", "https://user@example.test"), ("EMAIL_PUBLIC_ORIGIN", "https://example.test/path"),
])
def test_invalid_mail_config_disables_delivery(configured, monkeypatch, key, value):
    monkeypatch.setenv(key, value)
    assert not email_sender.delivery_available()
    with pytest.raises(email_sender.DeliveryUnavailable):
        email_sender.send_verification("learner@example.test", "test-token")


@pytest.mark.parametrize(("security", "port"), [("ssl", 465), ("starttls", 587)])
def test_send_verified_tls_link(configured, monkeypatch, security, port):
    monkeypatch.setenv("SMTP_SECURITY", security)
    connect = MagicMock()
    monkeypatch.setattr(email_sender.smtplib, "SMTP_SSL" if security == "ssl" else "SMTP", connect)
    smtp = connect.return_value.__enter__.return_value
    smtp.send_message.return_value = {}
    email_sender.send_verification("learner@example.test", "test-token")
    assert connect.call_args.args == ("smtp.example.test", port)
    if security == "ssl":
        ctx = connect.call_args.kwargs["context"]
    else:
        ctx = smtp.starttls.call_args.kwargs["context"]
        assert [call[0] for call in smtp.method_calls][:3] == ["starttls", "ehlo", "login"]
    assert ctx.check_hostname and ctx.verify_mode == ssl.CERT_REQUIRED
    message = smtp.send_message.call_args.args[0]
    assert "https://learn.example.test/#verify-email=test-token" in message.get_content()
    assert smtp.send_message.call_args.kwargs["to_addrs"] == ["learner@example.test"]
