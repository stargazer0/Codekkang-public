import hashlib
import re
import secrets
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response, Security
from fastapi.security import APIKeyCookie
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from ..database import transaction
from ..passwords import hash_password, verify_password
from ..personal_projects import Interest, save_interest
from ..studio_candidate_pool import prepare_interest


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
# An unknown username incurs the same password work as an existing account.
_DUMMY_HASH = "scrypt$32768$8$3$" + "00" * 16 + "$" + "00" * 32


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=256, repr=False)


Nickname = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=32)]
KST = timezone(timedelta(hours=9))


class PasswordChange(BaseModel):
    model_config = ConfigDict(extra="forbid")
    current_password: str = Field(min_length=1, max_length=256, repr=False)
    new_password: str = Field(min_length=8, max_length=128, repr=False)


class RegisterRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    username: str = Field(min_length=3, max_length=32, pattern=r"^[A-Za-z0-9_-]+$")
    password: str = Field(min_length=8, max_length=128, repr=False)
    interest: Interest = None
    nickname: Nickname | None = None


class Account(BaseModel):
    id: int
    username: str
    projectSlug: str | None
    nickname: str
    role: Literal["user", "admin"]
    is_admin: bool
    created_at: datetime | None


@dataclass(frozen=True)
class Learner:
    id: int
    username: str
    slug: str | None
    version: int | None
    nickname: str | None = None
    role: str = "user"
    created_at: datetime | None = None

    def account(self) -> Account:
        return Account(id=self.id, username=self.username, projectSlug=self.slug,
                       nickname=self.nickname or self.username, role=self.role,
                       is_admin=self.role == "admin", created_at=self.created_at)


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
        SELECT u.id, u.username, a.project_slug, a.version, u.nickname, u.role, u.created_at
        FROM sessions AS s
        JOIN users AS u ON u.id = s.user_id
        LEFT JOIN assignments AS a ON a.user_id = u.id
        WHERE s.token_hash = %s AND s.expires_at > UTC_TIMESTAMP()
          AND (u.status='active' OR (u.status='suspended'
               AND u.suspension_until <= DATE(UTC_TIMESTAMP() + INTERVAL 9 HOUR)))
    """
    cursor.execute(query + (" FOR UPDATE" if lock else ""), (digest,))
    row = cursor.fetchone()
    if row is None:
        raise HTTPException(401, "Sign in required.")
    return Learner(*row)


def _start_session(cursor, user_id: int, request: Request, response: Response) -> None:
    old_digest = _token_hash(request.cookies.get(SESSION_COOKIE))
    if old_digest is not None:
        cursor.execute("DELETE FROM sessions WHERE token_hash = %s", (old_digest,))
    token = secrets.token_urlsafe(32)
    cursor.execute(
        """
        INSERT INTO sessions(token_hash, user_id, expires_at)
        VALUES (%s, %s, TIMESTAMPADD(SECOND, %s, UTC_TIMESTAMP()))
        """,
        (_token_hash(token), user_id, SESSION_SECONDS),
    )
    response.set_cookie(
        SESSION_COOKIE, token, max_age=SESSION_SECONDS, httponly=True,
        secure=request.url.scheme == "https", samesite="lax", path="/",
    )


@router.post(
    "/auth/register", status_code=201, dependencies=mutation,
    responses=MUTATION_ERRORS | {409: {"description": "Username already registered"}},
)
def register(body: RegisterRequest, request: Request, response: Response) -> Account:
    encoded = hash_password(body.password)
    with transaction() as cursor:
        from pymysql.err import IntegrityError

        created = datetime.now(timezone.utc).replace(tzinfo=None)
        try:
            cursor.execute(
                "INSERT INTO users(username, password_hash, nickname, created_at) VALUES (%s, %s, %s, %s)",
                (body.username, encoded, body.nickname or body.username, created),
            )
        except IntegrityError as error:
            if error.args[0] == 1062:
                raise HTTPException(409, "이미 사용 중인 아이디 또는 닉네임이에요.") from error
            raise
        user_id = cursor.lastrowid
        if body.interest is not None:
            save_interest(cursor, user_id, body.interest)
            prepare_interest(cursor, user_id, body.interest)
        _start_session(cursor, user_id, request, response)
    return Learner(user_id, body.username, None, None, body.nickname, created_at=created).account()


@router.post("/auth/login", dependencies=mutation, responses=MUTATION_ERRORS | UNAUTHORIZED)
def login(body: LoginRequest, request: Request, response: Response) -> Account:
    with transaction() as cursor:
        cursor.execute(
            """
            SELECT u.id, u.username, u.password_hash, a.project_slug, a.version,
                   u.nickname, u.role, u.created_at, u.status, u.suspension_until, u.suspension_reason
            FROM users AS u LEFT JOIN assignments AS a ON a.user_id = u.id
            WHERE u.username = %s AND u.status <> 'deleted' FOR UPDATE
            """,
            (body.username,),
        )
        row = cursor.fetchone()
        verified = verify_password(body.password, row[2] if row else _DUMMY_HASH)
        if not row or not verified:
            raise HTTPException(401, "Invalid username or password.")
        if suspended(row[8], row[9], datetime.now(KST).date()):
            until = f"{row[9]}에 해제" if row[9] else "무기한"
            raise HTTPException(403, f"이용이 정지된 계정이에요. ({until}, 사유: {row[10]})")
        _start_session(cursor, row[0], request, response)
        return Learner(row[0], row[1], *row[3:8]).account()


def suspended(status: str, until: date | None, today: date) -> bool:
    return status == "suspended" and (until is None or until > today)


@router.post("/user/password", dependencies=mutation, responses=MUTATION_ERRORS | UNAUTHORIZED)
def change_password(body: PasswordChange, token: SessionToken) -> dict:
    digest = require_token(token)
    with transaction() as cursor:
        user = current_learner(cursor, digest, lock=True)
        cursor.execute("SELECT password_hash FROM users WHERE id=%s", (user.id,))
        if not verify_password(body.current_password, cursor.fetchone()[0]):
            raise HTTPException(400, "현재 비밀번호가 맞지 않아요.")
        cursor.execute("UPDATE users SET password_hash=%s WHERE id=%s", (hash_password(body.new_password), user.id))
        cursor.execute("DELETE FROM sessions WHERE user_id=%s AND token_hash<>%s", (user.id, digest))
    return {"success": True}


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
