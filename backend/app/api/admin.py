"""All administration is authorized in the same database transaction as the operation."""

from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
import secrets
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, StrictBool, StrictInt, StringConstraints

from .. import admin_report
from ..admin_content import ContentItem, Kind, content_items, write_item
from ..database import transaction
from ..passwords import hash_password
from .auth import KST, MUTATION_ERRORS, UNAUTHORIZED, SessionToken, current_learner, mutation, require_token


router = APIRouter(prefix="/api/admin", responses={
    **UNAUTHORIZED, 403: {"description": "Administrator access required"},
    404: {"description": "Member, project or content item not found"},
})
MODIFY = {"dependencies": mutation, "responses": MUTATION_ERRORS}
Reason = Annotated[str, StringConstraints(min_length=1, max_length=200, strip_whitespace=True)]


class Suspension(BaseModel):
    model_config = ConfigDict(extra="forbid")
    days: StrictInt | None
    reason: Reason


class RoleChange(BaseModel):
    model_config = ConfigDict(extra="forbid")
    is_admin: StrictBool


class Visibility(BaseModel):
    model_config = ConfigDict(extra="forbid")
    hidden: StrictBool
    reason: Reason | None = None


@contextmanager
def authorized(token, *, write=False):
    digest = require_token(token)
    with transaction() as cursor:
        if write:
            cursor.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")
        actor = current_learner(cursor, digest, lock=write)
        if actor.role != "admin":
            raise HTTPException(403, "관리자만 할 수 있어요.")
        yield cursor, actor


def audit(cursor, actor, action, target, detail="", user_id=None):
    cursor.execute("""
        INSERT INTO admin_audit_log(actor_id,actor,target_user_id,target,action,detail)
        VALUES (%s,%s,%s,%s,%s,%s)
    """, (actor.id, actor.username, user_id, target, action, detail[:500]))


def _invalidate(cursor, user_id):
    cursor.execute("DELETE FROM sessions WHERE user_id=%s", (user_id,))


@contextmanager
def manage_user(token, user_id, action, detail=""):
    with authorized(token, write=True) as (cursor, actor):
        if user_id == actor.id and action != "reset_password":
            raise HTTPException(400, "본인 계정에는 적용할 수 없어요.")
        cursor.execute("SELECT username FROM users WHERE id=%s AND status<>'deleted' FOR UPDATE", (user_id,))
        row = cursor.fetchone()
        if not row:
            raise HTTPException(404, "회원을 찾지 못했어요.")
        yield cursor, actor
        audit(cursor, actor, action, row[0], detail, user_id)


@router.get("/users")
def users(token: SessionToken) -> list[dict]:
    with authorized(token) as (cursor, _):
        return admin_report.users(cursor)


@router.get("/users/{user_id}")
def user_detail(user_id: int, token: SessionToken) -> dict:
    with authorized(token) as (cursor, _):
        return admin_report.detail(cursor, user_id)


@router.get("/stats")
def stats(token: SessionToken) -> dict:
    with authorized(token) as (cursor, _):
        return admin_report.stats(cursor)


@router.get("/audit-logs")
def logs(token: SessionToken) -> list[dict]:
    with authorized(token) as (cursor, _):
        return admin_report.logs(cursor)


@router.post("/users/{user_id}/suspend", **MODIFY)
def suspend(user_id: int, body: Suspension, token: SessionToken) -> dict:
    period = f"{body.days}일" if body.days else "무기한"
    with manage_user(token, user_id, "suspend", f"{period} · {body.reason}") as (cursor, actor):
        if body.days not in (1, 3, 7, 30, None):
            raise HTTPException(422, "정지 기간을 확인해 주세요.")
        now = datetime.now(KST)
        until = now.date() + timedelta(days=body.days) if body.days else None
        cursor.execute("""
            UPDATE users SET status='suspended', suspension_until=%s, suspension_reason=%s,
                             suspended_by=%s, suspended_at=%s WHERE id=%s
        """, (until, body.reason, actor.username, now.astimezone(timezone.utc).replace(tzinfo=None), user_id))
        _invalidate(cursor, user_id)
        return {"success": True, "suspension": {"until": until, "reason": body.reason,
                                               "by": actor.username, "at": now.isoformat(timespec="seconds")}}


@router.post("/users/{user_id}/unsuspend", **MODIFY)
def unsuspend(user_id: int, token: SessionToken) -> dict:
    with manage_user(token, user_id, "unsuspend") as (cursor, _):
        cursor.execute("""
            UPDATE users SET status='active', suspension_until=NULL, suspension_reason=NULL,
                             suspended_by=NULL, suspended_at=NULL WHERE id=%s
        """, (user_id,))
    return {"success": True}


@router.post("/users/{user_id}/admin", **MODIFY)
def change_role(user_id: int, body: RoleChange, token: SessionToken) -> dict:
    with manage_user(token, user_id, "grant_admin" if body.is_admin else "revoke_admin") as (cursor, _):
        cursor.execute("UPDATE users SET role=%s WHERE id=%s", ("admin" if body.is_admin else "user", user_id))
        _invalidate(cursor, user_id)
    return {"success": True}


@router.post("/users/{user_id}/reset-password", **MODIFY)
def reset_password(user_id: int, token: SessionToken) -> dict:
    with manage_user(token, user_id, "reset_password") as (cursor, _):
        temporary = secrets.token_urlsafe(18)
        cursor.execute("UPDATE users SET password_hash=%s WHERE id=%s", (hash_password(temporary), user_id))
        _invalidate(cursor, user_id)
    return {"temp_password": temporary}


@router.delete("/users/{user_id}", **MODIFY)
def delete_user(user_id: int, token: SessionToken) -> dict:
    with manage_user(token, user_id, "delete") as (cursor, _):
        # Retain foreign keys for historic submissions. A new signup gets a new ID.
        cursor.execute("""
            UPDATE users SET status='deleted', role='user', nickname=NULL, username=%s, password_hash='!',
                             suspension_until=NULL, suspension_reason=NULL, suspended_by=NULL, suspended_at=NULL
            WHERE id=%s
        """, (f"deleted:{user_id}", user_id))
        _invalidate(cursor, user_id)
    return {"success": True}


@router.get("/studio-projects")
def studio_projects(token: SessionToken) -> list[dict]:
    with authorized(token) as (cursor, _):
        return admin_report.projects(cursor)


@router.get("/studio-projects/{project_id}")
def studio_detail(project_id: UUID, token: SessionToken) -> dict:
    with authorized(token) as (cursor, _):
        return admin_report.projects(cursor, str(project_id))[0]


@router.post("/studio-projects/{project_id}/hide", **MODIFY)
def visibility(project_id: UUID, body: Visibility, token: SessionToken) -> dict:
    key = str(project_id)
    with authorized(token, write=True) as (cursor, actor):
        if body.hidden and not body.reason:
            raise HTTPException(422, "숨기는 이유를 적어주세요.")
        cursor.execute("""
            SELECT u.id FROM users u JOIN studio_projects p ON u.id=p.user_id
            WHERE p.id=%s AND u.status<>'deleted' FOR UPDATE
        """, (key,))
        owner = cursor.fetchone()
        if not owner:
            raise HTTPException(404, "프로젝트를 찾지 못했어요.")
        cursor.execute("DELETE FROM studio_hidden WHERE studio_id=%s", (key,))
        hidden = None
        if body.hidden:
            cursor.execute("INSERT INTO studio_hidden(studio_id,reason,hidden_by) VALUES (%s,%s,%s)",
                           (key, body.reason, actor.username))
            cursor.execute("SELECT hidden_at FROM studio_hidden WHERE studio_id=%s", (key,))
            hidden = {"reason": body.reason, "by": actor.username, "at": admin_report.local_time(cursor.fetchone()[0])}
        audit(cursor, actor, "hide_project" if body.hidden else "unhide_project", key, body.reason or "", owner[0])
        return {"success": True, "hidden": hidden}


@router.get("/content/{kind}")
def content(kind: Kind, token: SessionToken) -> list[dict]:
    with authorized(token) as (cursor, _):
        return content_items(cursor, kind)


def _publish(token, kind, key, body):
    action = "content_create" if key is None else "content_delete" if body is None else "content_update"
    with authorized(token, write=True) as (cursor, actor):
        result = write_item(cursor, kind, key, body)
        label = result.get("term") or result.get("target") or result["question"]
        audit(cursor, actor, action, result["id"], f"{kind} · {label}")
        return result


@router.post("/content/{kind}", **MODIFY)
def create_content(kind: Kind, body: ContentItem, token: SessionToken) -> dict:
    return _publish(token, kind, None, body)


@router.put("/content/{kind}/{item_id}", **MODIFY)
def update_content(kind: Kind, item_id: str, body: ContentItem, token: SessionToken) -> dict:
    return _publish(token, kind, item_id, body)


@router.delete("/content/{kind}/{item_id}", **MODIFY)
def delete_content(kind: Kind, item_id: str, token: SessionToken) -> dict:
    _publish(token, kind, item_id, None)
    return {"success": True}
