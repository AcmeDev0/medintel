"""One opaque random key per named account. Store only its digest."""
import hashlib
import hmac
import secrets
from typing import Literal

from fastapi import Header, HTTPException
from pydantic import Field
from starlette.concurrency import run_in_threadpool

from app import workbench as wb
from app.config import settings
from app.security import _extract_bearer_token


class Username(wb.InputModel):
    username: str = Field(pattern=r"^[a-z][a-z0-9_-]{2,49}$")


class Account(Username):
    role: Literal["researcher", "research_reviewer", "expert"]


class Membership(Username):
    access: Literal["editor", "remove", "owner"]


def digest(key):
    return hashlib.sha256(key.encode()).hexdigest()


def lookup(key):
    if settings.admin_key_configured and hmac.compare_digest(
        key.encode(), settings.ADMIN_API_KEY.strip().encode()
    ):
        return {"username": wb.ADMIN, "role": "admin"}
    if key:
        with wb.database() as db:
            user = db.execute("SELECT username, role FROM accounts WHERE digest=?", (digest(key),)).fetchone()
            if user:
                return dict(user)
    if not settings.admin_key_configured and not key:
        raise HTTPException(503, "Supply an individual key or configure administrator access.")
    raise HTTPException(401, "Invalid or revoked access key")


async def authenticate(x_api_key: str | None = Header(None), authorization: str | None = Header(None)):
    key = (x_api_key or _extract_bearer_token(authorization) or "").strip()
    user = await run_in_threadpool(lookup, key)
    token = wb.principal.set(user["username"])
    try:
        yield user
    finally:
        wb.principal.reset(token)


def administer(data: Username, action: str):
    if wb.identity() != wb.ADMIN:
        raise HTTPException(403, "Administrator access required")
    if data.username == wb.ADMIN:
        raise HTTPException(422, "Reserved name")
    key = secrets.token_urlsafe(32)
    with wb.database() as db:
        if action == "create":
            if db.execute("SELECT 1 FROM accounts WHERE username=?", (data.username,)).fetchone():
                raise HTTPException(409, "Account already exists")
            db.execute("INSERT INTO accounts VALUES (?, ?, ?)", (data.username, digest(key), data.role))
        else:
            changed = db.execute("UPDATE accounts SET digest=? WHERE username=?",
                                 (None if action == "disable" else digest(key), data.username))
            if not changed.rowcount:
                raise HTTPException(404, "Account unavailable")
    return {"username": data.username, "key": None if action == "disable" else key}


def membership(project_id, data: Membership):
    with wb.database() as db:
        wb.require_project(db, project_id)
        actor = wb.identity()
        if not db.execute("SELECT 1 FROM members WHERE project_id=? AND username=? AND access='owner'",
                          (project_id, actor)).fetchone():
            raise HTTPException(403, "Only the project owner can change membership")
        if data.username == actor or data.username == wb.ADMIN:
            raise HTTPException(422, "Choose another named account")
        if data.access != "remove" and not db.execute(
            "SELECT 1 FROM accounts WHERE username=? AND digest IS NOT NULL", (data.username,)
        ).fetchone():
            raise HTTPException(404, "Active account unavailable")
        if data.access == "owner":
            if actor != wb.ADMIN:
                raise HTTPException(403, "Only legacy projects can be assigned")
            db.execute("DELETE FROM members WHERE project_id=? AND username=?", (project_id, actor))
        if data.access == "remove":
            db.execute("DELETE FROM members WHERE project_id=? AND username=?", (project_id, data.username))
        else:
            db.execute("INSERT INTO members VALUES (?, ?, ?) ON CONFLICT(project_id, username) DO UPDATE SET access=excluded.access",
                       (project_id, data.username, data.access))
        wb.event(db, project_id, "membership_changed", actor, None, data.model_dump())
    return data
