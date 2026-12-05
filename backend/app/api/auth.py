import hashlib
import re
import secrets
from dataclasses import dataclass
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response, Security
from fastapi.security import APIKeyCookie
from pydantic import BaseModel, ConfigDict, Field

from ..database import transaction
from ..passwords import verify_password


router = APIRouter(prefix="/api", responses={503: {"description": "Database unavailable"}})
UNAUTHORIZED = {401: {"description": "Invalid credentials or session"}}
MUTATION_ERRORS = {
    403: {"description": "Origin or request header rejected"},
    415: {"description": "JSON content type required"},
}
SESSION_COOKIE = "codekkang_session"
SESSION_SECONDS = 8 * 60 * 60
session_cookie = APIKeyCookie(name=SESSION_COOKIE, auto_error=False)
SessionToken = Annotated[str | None, Security(session_cookie)]
# An unknown username incurs the same password work as an assigned account.
_DUMMY_HASH = "scrypt$32768$8$3$" + "00" * 16 + "$" + "00" * 32


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=256, repr=False)


class Account(BaseModel):
    username: str
    projectSlug: str


@dataclass(frozen=True)
class Learner:
    id: int
    username: str
    slug: str
    version: int

    def account(self) -> Account:
        return Account(username=self.username, projectSlug=self.slug)


def require_mutation_headers(
    request: Request,
    marker: Annotated[str | None, Header(alias="X-Codekkang-Request")] = None,
) -> None:
    if marker != "1":
        raise HTTPException(403, "Request header required.")
    origins = request.headers.getlist("origin")
    if origins and origins != [str(request.url.replace(path="", query="", fragment=""))]:
        raise HTTPException(403, "Cross-origin request rejected.")
    if request.headers.get("content-type", "").split(";", 1)[0].strip().lower() != "application/json":
        raise HTTPException(415, "JSON content type required.")


mutation = [Depends(require_mutation_headers)]


def _token_hash(token: str | None) -> str | None:
    if token is None or not re.fullmatch(r"[A-Za-z0-9_-]{43}", token):
        return None
    return hashlib.sha256(token.encode("ascii")).hexdigest()


def require_token(token: str | None) -> str:
    digest = _token_hash(token)
    if digest is None:
        raise HTTPException(401, "Sign in required.")
    return digest


def current_learner(cursor, digest: str, *, lock: bool = False) -> Learner:
    # A locking read serializes submissions across every session for this user.
    query = """
        SELECT u.id, u.username, a.project_slug, a.version
        FROM sessions AS s
        JOIN users AS u ON u.id = s.user_id
        JOIN assignments AS a ON a.user_id = u.id
        WHERE s.token_hash = %s AND s.expires_at > UTC_TIMESTAMP()
    """
    cursor.execute(query + (" FOR UPDATE" if lock else ""), (digest,))
    row = cursor.fetchone()
    if row is None:
        raise HTTPException(401, "Sign in required.")
    return Learner(*row)


@router.post("/auth/login", dependencies=mutation, responses=MUTATION_ERRORS | UNAUTHORIZED)
def login(body: LoginRequest, request: Request, response: Response) -> Account:
    with transaction() as cursor:
        cursor.execute(
            """
            SELECT u.id, u.username, u.password_hash, a.project_slug
            FROM users AS u JOIN assignments AS a ON a.user_id = u.id
            WHERE u.username = %s
            """,
            (body.username,),
        )
        row = cursor.fetchone()
        verified = verify_password(body.password, row[2] if row else _DUMMY_HASH)
        if not row or not verified:
            raise HTTPException(401, "Invalid username or password.")
        old_digest = _token_hash(request.cookies.get(SESSION_COOKIE))
        if old_digest is not None:
            cursor.execute("DELETE FROM sessions WHERE token_hash = %s", (old_digest,))
        token = secrets.token_urlsafe(32)
        cursor.execute(
            """
            INSERT INTO sessions(token_hash, user_id, expires_at)
            VALUES (%s, %s, TIMESTAMPADD(SECOND, %s, UTC_TIMESTAMP()))
            """,
            (_token_hash(token), row[0], SESSION_SECONDS),
        )
    response.set_cookie(
        SESSION_COOKIE, token, max_age=SESSION_SECONDS, httponly=True,
        secure=request.url.scheme == "https", samesite="lax", path="/",
    )
    return Account(username=row[1], projectSlug=row[3])


@router.get("/auth/me", responses=UNAUTHORIZED)
def me(token: SessionToken) -> Account:
    digest = require_token(token)
    with transaction() as cursor:
        return current_learner(cursor, digest).account()


@router.post("/auth/logout", status_code=204, dependencies=mutation, responses=MUTATION_ERRORS)
def logout(request: Request, token: SessionToken) -> Response:
    digest = _token_hash(token)
    if digest is not None:
        with transaction() as cursor:
            cursor.execute("DELETE FROM sessions WHERE token_hash = %s", (digest,))
    response = Response(status_code=204)
    response.delete_cookie(
        SESSION_COOKIE, path="/", httponly=True, secure=request.url.scheme == "https", samesite="lax",
    )
    return response
