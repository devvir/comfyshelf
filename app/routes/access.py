"""Signing in and out, the first visit, passwords, switching spaces, and from where the page may be reached."""
from __future__ import annotations

import time

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel

from ..importing import nearby
from .. import access, db, limits, manager, may, prefs, users
from .. import schemas as S
from ..words import plural

router = APIRouter(dependencies=[may.anyone])


def _slow() -> None:
    """A wrong guess waits a second."""
    time.sleep(1)


def _guessing(request: Request, name: str) -> tuple[str, str]:
    """Who is trying a password: the account from this device, and the device. Too many wrong ones in a row: told
    to wait. Wrong guesses from one device never keep the account's owner, on another, from signing in."""
    ip, who = access.client_ip(request.headers, request.client.host if request.client else None), name.strip().lower()
    keys = (f"name:{who}|ip:{ip}", f"ip:{ip}")
    wait = max(users.attempts.wait(*keys), users.attempts_by_name.wait(f"name:{who}"))
    if wait:
        mins = -(-wait // 60)
        raise HTTPException(429, f"Too many wrong passwords. Try again in {plural(mins, 'minute')}.")
    return keys


def _cookie(response: Response, w: users.Who, request: Request) -> None:
    https = (request.headers.get("x-forwarded-proto") or request.url.scheme) == "https"
    response.set_cookie(access.COOKIE, users.session(w.user, w.profile), max_age=access.DAYS * 86400, httponly=True, samesite="strict", path="/",
                        secure=https)  # over https the cookie never travels in the clear


def _profile_out(c, p: dict, w: users.Who | None) -> dict:
    owner = c.execute("SELECT name FROM users WHERE id = ?", (p["owner"],)).fetchone() if p["owner"] is not None else None
    shared_with = [r["name"] for r in c.execute("SELECT u.name FROM user_profiles up JOIN users u ON u.id = up.user_id WHERE up.profile_id = ? ORDER BY lower(u.name)", (p["id"],))] \
        if p["owner"] is None and w and w.root else []
    return {"id": p["id"], "name": p["name"], "own": p["owner"] is not None, "owner": owner["name"] if owner else None, "users": shared_with,
            "adds": bool(w and users.may_add(w.user, p))}


def _user_out(c, u: dict) -> dict:
    shared = [r["name"] for r in c.execute("SELECT p.name FROM user_profiles up JOIN profiles p ON p.id = up.profile_id WHERE up.user_id = ? ORDER BY lower(p.name)", (u["id"],))]
    return {"id": u["id"], "name": u["name"], "role": u["role"], "disabled": bool(u["disabled"]), "must_set": bool(u["must_set"]), "profiles": shared,
            "can_download": (may := limits.of(c, u))["download"], "limits": may}


def me() -> users.Who:
    w = users.current()
    if not w:
        raise HTTPException(401, "Sign in to continue.")
    return w


def root_only() -> users.Who:
    w = me()
    if not w.root:
        raise HTTPException(403, "Only root can do this.")
    return w


@router.get("/api/access", response_model=S.Access)
def state():
    """Who is signed in, in which space, and what the page is open to."""
    at, c = time.time(), db.connect()
    w = users.current()
    plist = users.profiles_of(c, w.user) if w else []
    return {"protected": access.protected(), "signed_in": w is not None, "asked": access.asked(), "level": access.level(), "guest": users.guest_enabled(),
            "user": _user_out(c, w.user) if w else None, "profile": _profile_out(c, w.profile, w) if w else None,
            "profiles": [_profile_out(c, p, w) for p in plist], "can_add": bool(w and w.can_add),
            "install": nearby.install_id(), "now": at}


class SignIn(BaseModel):
    name: str = "root"
    password: str


@router.post("/api/access/sign-in", response_model=S.Ok)
def sign_in(body: SignIn, request: Request, response: Response):
    c = db.connect()
    keys = _guessing(request, body.name)
    u = users.user_by_name(c, body.name)
    if not u or u["disabled"] or u["role"] == users.GUEST or not users.check_hash(u["pw_hash"], body.password):
        users.attempts.failed(*keys)
        users.attempts_by_name.failed(f"name:{body.name.strip().lower()}")
        _slow()
        raise HTTPException(401, "The name or the password is wrong.")
    users.attempts.ok(*keys)
    _cookie(response, users.Who(u, users.own_profile(c, u)), request)
    return {"ok": True}


@router.post("/api/access/sign-in/guest", response_model=S.Ok)
def sign_in_guest(response: Response, request: Request):
    """The guest: no password, when root lets it in."""
    if not users.guest_enabled():
        raise HTTPException(403, "Guest access is off.")
    c = db.connect()
    g = users.guest(c)
    _cookie(response, users.Who(g, users.own_profile(c, g)), request)
    return {"ok": True}


@router.post("/api/access/sign-out", response_model=S.Ok)
def sign_out(request: Request, response: Response):
    users.end_session(db.connect(), request.cookies.get(access.COOKIE))
    response.delete_cookie(access.COOKIE, path="/")
    return {"ok": True}


class PasswordIn(BaseModel):
    password: str | None  # None: no password (root only)
    current: str | None = None


@router.put("/api/access/password", response_model=S.Ok)
def password(body: PasswordIn, request: Request, response: Response):
    """Your own password: the current one first, when you have one (not after root gave you a new one)."""
    w = me()
    c = db.connect()
    u = dict(c.execute("SELECT * FROM users WHERE id = ?", (w.user["id"],)).fetchone())
    if u["role"] == users.GUEST:
        raise HTTPException(403, "The guest has no password to set.")
    keys = _guessing(request, u["name"])
    if u["pw_hash"] and not u["must_set"] and not (body.current is not None and users.check_hash(u["pw_hash"], body.current)):
        users.attempts.failed(*keys)
        _slow()
        raise HTTPException(401, "The current password is wrong.")
    if body.password is None and (access.level() != "local" or _tailscale_on()):
        raise HTTPException(400, "Root needs a password while other devices can reach ComfyShelf.")
    try:
        users.set_password(c, u, body.password or None)
    except ValueError as e:
        raise HTTPException(400, str(e)) from None
    access.mark_asked()
    if body.password:  # you stay signed in (a new key: a new cookie)
        _cookie(response, users.Who(dict(c.execute("SELECT * FROM users WHERE id = ?", (u["id"],)).fetchone()), w.profile), request)
    return {"ok": True}


@router.post("/api/access/open", response_model=S.Ok)
def leave_open():
    """The first visit's answer: no password."""
    if access.protected():
        raise HTTPException(409, "A password is already set.")
    access.leave_open()
    return {"ok": True}


class ProfileIn(BaseModel):
    id: int


@router.put("/api/access/profile", response_model=S.Ok)
def switch(body: ProfileIn, response: Response, request: Request):
    """Into another of your spaces."""
    w = me()
    c = db.connect()
    p = c.execute("SELECT * FROM profiles WHERE id = ?", (body.id,)).fetchone()
    if not p or not users.may_use(c, w.user, dict(p)):
        raise HTTPException(404, "That space no longer exists.")
    _cookie(response, users.Who(w.user, dict(p)), request)
    return {"ok": True}


# ---------------------------------------------------------------- from where: the builder sets where the page answers (WEB_HOST)
def _address() -> dict:
    try:
        return manager.remote()
    except manager.ManagerError:
        return {"on": False, "address": None}


@router.get("/api/access/reach", response_model=S.Reach)
def reach():
    me()
    r = _address()
    from .. import tunnel
    return {"level": access.level(), "address": r.get("address") if access.level() != "local" else None, "applying": False,
            "public": tunnel.public_url() if access.level() == "everywhere" else None, "port": tunnel.web_port()}


class ReachIn(BaseModel):
    level: str


@router.put("/api/access/reach", response_model=S.Ok, dependencies=[may.root])
def set_reach(body: ReachIn):
    """How far the page reaches: this machine, the local network, or everywhere (root needs a password then)."""
    root_only()
    if body.level not in access.LEVELS:
        raise HTTPException(400, "The reach is local, lan or everywhere.")
    if body.level != "local" and not access.protected():
        raise HTTPException(400, "Set a password for root first.")
    prefs.put("access.where.level", body.level)
    try:
        manager.set_remote(body.level != "local")
    except manager.ManagerError as e:
        raise HTTPException(400, str(e)) from None
    return {"ok": True}


# ---------------------------------------------------------------- Tailscale: the page over HTTPS on your tailnet
def _tailscale() -> dict:
    try:
        return manager.tailscale()
    except manager.ManagerError:
        return {"state": "unavailable"}


def _tailscale_on() -> bool:
    return _tailscale().get("state") not in ("off", "unavailable")


@router.get("/api/access/tailscale", response_model=S.Tailscale, dependencies=[may.root])
def tailscale():
    """The page's Tailscale node: off, starting, login (the link to sign this machine in), no-https (certificates off
    for the tailnet), running (its https address), or unavailable (no builder: development)."""
    root_only()
    t = _tailscale()
    return {"state": t.get("state", "unavailable"), "login": t.get("login"), "address": t.get("address")}


class TailscaleIn(BaseModel):
    on: bool


@router.put("/api/access/tailscale", response_model=S.Ok, dependencies=[may.root])
def set_tailscale(body: TailscaleIn):
    """Tailscale on or off (the builder runs ./shelf tailscale). Your tailnet's devices reach the page: root needs a
    password first."""
    root_only()
    if body.on and not access.protected():
        raise HTTPException(400, "Set a password for root first.")
    try:
        manager.set_tailscale(body.on)
    except manager.ManagerError as e:
        raise HTTPException(409, str(e)) from None
    return {"ok": True}
