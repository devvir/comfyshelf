"""Signing in, the password, and remote access (whether other devices can reach the page)."""
from __future__ import annotations

import time

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel

from .. import access, manager
from .. import schemas as S

router = APIRouter()


def _signed_in(request: Request) -> bool:
    return access.valid(request.cookies.get(access.COOKIE))


def _cookie(response: Response) -> None:
    response.set_cookie(access.COOKIE, access.session(), max_age=access.DAYS * 86400, httponly=True, samesite="strict", path="/")


@router.get("/api/access", response_model=S.Access)
def state(request: Request):
    """Whether there's a password, whether you're signed in, whether the first visit asked."""
    return {"protected": access.protected(), "signed_in": not access.protected() or _signed_in(request), "asked": access.asked()}


class SignIn(BaseModel):
    password: str


@router.post("/api/access/sign-in", response_model=S.Ok)
def sign_in(body: SignIn, response: Response):
    if not access.protected():
        return {"ok": True}
    if not access.check(body.password):
        time.sleep(1)  # guessing is slow
        raise HTTPException(401, "wrong password")
    _cookie(response)
    return {"ok": True}


@router.post("/api/access/sign-out", response_model=S.Ok)
def sign_out(response: Response):
    response.delete_cookie(access.COOKIE, path="/")
    return {"ok": True}


class PasswordIn(BaseModel):
    password: str | None  # None: no password
    current: str | None = None


@router.put("/api/access/password", response_model=S.Ok)
def password(body: PasswordIn, request: Request, response: Response):
    """Set, change or remove the password: the current one first, when there is one."""
    if access.protected() and not (_signed_in(request) and body.current is not None and access.check(body.current)):
        time.sleep(1)
        raise HTTPException(401, "the current password, first")
    try:
        access.set_password(body.password or None)
    except ValueError as e:
        raise HTTPException(400, str(e)) from None
    if body.password:
        _cookie(response)  # you stay signed in
    return {"ok": True}


@router.post("/api/access/open", response_model=S.Ok)
def leave_open():
    """The first visit's answer: no password."""
    if access.protected():
        raise HTTPException(409, "there is a password")
    access.leave_open()
    return {"ok": True}


# remote access: the builder sets where the page answers (WEB_HOST) and restarts it
def _guard(request: Request) -> None:
    if not access.allowed("/", request.cookies.get(access.COOKIE)):
        raise HTTPException(401, "sign in")


@router.get("/api/access/remote", response_model=S.Remote)
def remote(request: Request):
    _guard(request)
    return manager.remote()


class RemoteIn(BaseModel):
    on: bool


@router.put("/api/access/remote", response_model=S.Ok)
def set_remote(body: RemoteIn, request: Request):
    """Let other devices reach the page (on), or this machine only (off)."""
    _guard(request)
    try:
        manager.set_remote(body.on)
    except manager.ManagerError as e:
        raise HTTPException(400, str(e)) from None
    return {"ok": True}
