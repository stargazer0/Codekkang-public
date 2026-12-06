"""Send account verification links using the application's configured origin and SMTP relay."""

import os
import smtplib
import ssl
from dataclasses import dataclass, field
from email.errors import HeaderParseError
from email.headerregistry import Address
from email.message import EmailMessage
from urllib.parse import urlsplit


class DeliveryUnavailable(Exception):
    pass


@dataclass(frozen=True)
class MailSettings:
    host: str
    port: int
    security: str
    sender: str
    origin: str
    username: str
    password: str = field(repr=False)


def _settings() -> MailSettings:
    host = os.getenv("SMTP_HOST", "").strip()
    sender = os.getenv("SMTP_FROM", "").strip()
    origin = os.getenv("EMAIL_PUBLIC_ORIGIN", "").strip()
    security = os.getenv("SMTP_SECURITY", "starttls").strip().lower()
    username = os.getenv("SMTP_USERNAME", "")
    password = os.getenv("SMTP_PASSWORD", "")
    if not host or not sender or security not in {"ssl", "starttls"} or bool(username) != bool(password):
        raise DeliveryUnavailable()
    try:
        port = int(os.getenv("SMTP_PORT") or ("465" if security == "ssl" else "587"))
        url = urlsplit(origin)
        address = Address(addr_spec=sender)
        if (not 0 < port < 65536 or url.scheme != "https" or not url.hostname or url.username is not None
                or url.path not in ("", "/") or url.query or url.fragment or not sender.isascii()
                or not address.username or not address.domain or address.addr_spec != sender
                or any(c.isspace() or c == "\\" for c in origin + host) or url.port == 0):
            raise ValueError
    except (ValueError, HeaderParseError) as error:
        raise DeliveryUnavailable() from error
    return MailSettings(host, port, security, sender, origin.rstrip("/"), username, password)


def delivery_available() -> bool:
    try:
        _settings()
        return True
    except DeliveryUnavailable:
        return False


def send_verification(email: str, token: str) -> None:
    settings = _settings()
    message = EmailMessage()
    message["From"] = settings.sender
    message["To"] = email
    message["Subject"] = "코드깡 계정 이메일 인증"
    message.set_content(
        "코드깡에서 이메일 연결을 요청했습니다. 15분 안에 아래 링크를 열고 "
        "요청한 계정으로 로그인한 뒤 연결을 확인해 주세요.\n\n"
        f"{settings.origin}/#verify-email={token}\n\n"
        "본인이 요청하지 않았다면 이 메일을 무시해 주세요."
    )
    try:
        context = ssl.create_default_context()
        if settings.security == "ssl":
            connection = smtplib.SMTP_SSL(settings.host, settings.port, context=context, timeout=8)
        else:
            connection = smtplib.SMTP(settings.host, settings.port, timeout=8)
        with connection as smtp:
            if settings.security == "starttls":
                smtp.starttls(context=context)
                smtp.ehlo()
            if settings.username:
                smtp.login(settings.username, settings.password)
            if smtp.send_message(message, from_addr=settings.sender, to_addrs=[email]):
                raise DeliveryUnavailable()
    except (OSError, smtplib.SMTPException, UnicodeError) as error:
        raise DeliveryUnavailable() from error
