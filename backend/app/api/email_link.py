"""Connect an authenticated legacy learner to a verified email on the same DB server."""

import hashlib
import re
import secrets
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field, field_validator
from pymysql.err import IntegrityError

from ..database import transaction
from ..integrations import email_sender
from ..passwords import verify_password
from .auth import MUTATION_ERRORS, UNAUTHORIZED, SessionToken, current_learner, mutation, require_token


router = APIRouter(prefix="/api/account/email-link", responses={
    **UNAUTHORIZED, 503: {"description": "Database or email delivery unavailable"},
})
_ATOM = r"[A-Za-z0-9!#$%&'*+/=?^_`{|}~-]+"
_DOMAIN_LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")


class RequestLink(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=256, repr=False)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        local, _, domain = value.strip(" ").rpartition("@")
        try:
            domain = domain.encode("idna").decode("ascii").lower()
        except UnicodeError as error:
            raise ValueError("Invalid email address.") from error
        labels = domain.split(".")
        if (len(local) > 64 or not re.fullmatch(rf"{_ATOM}(?:\.{_ATOM})*", local)
                or len(labels) < 2 or not all(_DOMAIN_LABEL.fullmatch(label) for label in labels)
                or len(local) + 1 + len(domain) > 254):
            raise ValueError("Invalid email address.")
        return f"{local}@{domain}"


class ConfirmLink(BaseModel):
    model_config = ConfigDict(extra="forbid")
    token: str = Field(min_length=43, max_length=43, pattern=r"^[A-Za-z0-9_-]{43}$", repr=False)


class LinkStatus(BaseModel):
    email: str | None
    deliveryAvailable: bool


class LinkSent(BaseModel):
    status: Literal["sent"] = "sent"


def _linked_email(cursor, user_id: int) -> str | None:
    cursor.execute("SELECT email FROM account_email_links WHERE user_id = %s", (user_id,))
    row = cursor.fetchone()
    return row[0] if row else None


def _digest(value: str) -> str:
    return hashlib.sha256(value.encode("ascii")).hexdigest()


@router.get("")
def link_status(token: SessionToken) -> LinkStatus:
    session = require_token(token)
    with transaction() as cursor:
        learner = current_learner(cursor, session)
        return LinkStatus(email=_linked_email(cursor, learner.id), deliveryAvailable=email_sender.delivery_available())


@router.post("/request", status_code=202, dependencies=mutation, responses={
    **MUTATION_ERRORS, 409: {"description": "This learner is already linked"},
    429: {"description": "Resend cooldown"},
})
def request_link(body: RequestLink, token: SessionToken) -> LinkSent:
    session = require_token(token)
    with transaction() as cursor:
        learner = current_learner(cursor, session, lock=True)
        if not email_sender.delivery_available():
            raise HTTPException(503, "Email delivery unavailable.")
        if _linked_email(cursor, learner.id) is not None:
            raise HTTPException(409, "This learner is already linked.")
        cursor.execute("SELECT password_hash FROM users WHERE id = %s", (learner.id,))
        if not verify_password(body.password, cursor.fetchone()[0]):
            raise HTTPException(403, "Current password required.")
        cursor.execute("""
            SELECT 1 FROM email_link_challenges
            WHERE user_id = %s AND requested_at > UTC_TIMESTAMP(6) - INTERVAL 60 SECOND
        """, (learner.id,))
        if cursor.fetchone() is not None:
            raise HTTPException(429, "Please wait before requesting another email.", headers={"Retry-After": "60"})
        raw = secrets.token_urlsafe(32)
        digest = _digest(raw)
        # Replace only this learner's reservation while the user lock is held.
        # Both statements roll back together if the fresh insert fails.
        cursor.execute("DELETE FROM email_link_challenges WHERE user_id = %s", (learner.id,))
        cursor.execute("""
            INSERT INTO email_link_challenges(user_id, email, token_hash, requested_at, expires_at)
            VALUES (%s, %s, %s, UTC_TIMESTAMP(6), UTC_TIMESTAMP(6) + INTERVAL 15 MINUTE)
        """, (learner.id, body.email, digest))

    # The recipient can use the link as soon as SMTP accepts it. Never hold a DB lock during delivery.
    try:
        email_sender.send_verification(body.email, raw)
    except email_sender.DeliveryUnavailable:
        with transaction() as cursor:
            cursor.execute("""
                UPDATE email_link_challenges SET expires_at = UTC_TIMESTAMP(6)
                WHERE user_id = %s AND token_hash = %s
            """, (learner.id, digest))
        raise HTTPException(503, "Email delivery unavailable.") from None
    return LinkSent()


@router.post("/confirm", dependencies=mutation, responses={
    **MUTATION_ERRORS, 400: {"description": "Invalid or expired verification link"},
    409: {"description": "Account linking conflict"},
})
def confirm_link(body: ConfirmLink, token: SessionToken) -> LinkStatus:
    session = require_token(token)
    with transaction() as cursor:
        learner = current_learner(cursor, session, lock=True)
        cursor.execute("""
            SELECT email FROM email_link_challenges
            WHERE user_id = %s AND token_hash = %s AND expires_at > UTC_TIMESTAMP(6)
            FOR UPDATE
        """, (learner.id, _digest(body.token)))
        row = cursor.fetchone()
        if row is None:
            raise HTTPException(400, "Invalid or expired verification link.")
        email = row[0]
        try:
            cursor.execute("INSERT INTO codegang.users(email, nickname) VALUES (%s, %s)", (email, learner.username[:30]))
            cursor.execute("""
                INSERT INTO account_email_links(user_id, codegang_user_id, email, verified_at)
                VALUES (%s, %s, %s, UTC_TIMESTAMP(6))
            """, (learner.id, cursor.lastrowid, email))
        except IntegrityError as error:
            if error.args[0] == 1062:
                # Both inserts roll back, including a new target identity if the bridge insert conflicted.
                raise HTTPException(409, "Unable to link this account.") from None
            raise
        cursor.execute("DELETE FROM email_link_challenges WHERE user_id = %s", (learner.id,))
    return LinkStatus(email=email, deliveryAvailable=email_sender.delivery_available())
