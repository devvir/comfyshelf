"""root's: the users and the shared spaces (users.py)."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from .. import db, limits, may, users
from .. import schemas as S
from .access import _profile_out, _user_out, root_only

router = APIRouter(dependencies=[may.anyone])


@router.get("/api/users", response_model=list[S.UserOut], dependencies=[may.root])
def listing():
    root_only()
    c = db.connect()
    return [_user_out(c, dict(u)) for u in c.execute("SELECT * FROM users ORDER BY (role = 'root') DESC, (role = 'guest'), lower(name)")]


class NameIn(BaseModel):
    name: str


@router.post("/api/users", response_model=S.NewUser, dependencies=[may.root])
def create(body: NameIn):
    """A user with a space of their own and a one-time password (shown once; they set their own next)."""
    root_only()
    c = db.connect()
    try:
        u, pw = users.create_user(c, body.name)
    except ValueError as e:
        raise HTTPException(400, str(e)) from None
    from .. import context
    if context.settings.output_ready():  # (else the mover makes it when the drive is back)
        users.folder(context.settings.scan_dirs[0], users.own_profile(c, u)).mkdir(parents=True, exist_ok=True)
    return {"user": _user_out(c, u), "password": pw}


def _user(c, uid: int) -> dict:
    u = c.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()
    if not u:
        raise HTTPException(404, "That user no longer exists.")
    return dict(u)


@router.post("/api/users/{uid}/reset", response_model=S.NewUser, dependencies=[may.root])
def reset(uid: int):
    """A new one-time password for a user who forgot theirs."""
    root_only()
    c = db.connect()
    u = _user(c, uid)
    if u["role"] != "user":
        raise HTTPException(400, "Only a user's password can be reset.")
    pw = users.reset_password(c, u)
    return {"user": _user_out(c, _user(c, uid)), "password": pw}


class UserIn(BaseModel):
    disabled: bool | None = None
    can_download: bool | None = None  # (the limit "download", as it was asked before there were others)
    limits: dict[str, bool] = {}      # what root lets the user do, by the limit's id (app/limits.py)


@router.put("/api/users/{uid}", response_model=S.Ok, dependencies=[may.root])
def update(uid: int, body: UserIn):
    root_only()
    c = db.connect()
    u = _user(c, uid)
    try:
        if body.disabled is not None:
            users.set_disabled(c, u, body.disabled)
        for what, may_ in {**({"download": body.can_download} if body.can_download is not None else {}), **body.limits}.items():
            limits.put(c, u, what, may_)
    except ValueError as e:
        raise HTTPException(400, str(e)) from None
    return {"ok": True}


class LimitOut(BaseModel):
    id: str
    label: str
    tip: str


@router.get("/api/limits", response_model=list[LimitOut], dependencies=[may.root])
def all_limits():
    """What root can let each user do: the columns of the Users page."""
    root_only()
    return [{"id": x.id, "label": x.label, "tip": x.tip} for x in limits.ALL.values()]


@router.get("/api/profiles", response_model=list[S.ProfileOut], dependencies=[may.root])
def profiles():
    """Every space (root's view): users' own, then the shared ones."""
    w = root_only()
    c = db.connect()
    return [_profile_out(c, p, w) for p in users.profiles_of(c, w.user)]


@router.post("/api/profiles", response_model=S.ProfileOut, dependencies=[may.root])
def create_profile(body: NameIn):
    w = root_only()
    c = db.connect()
    try:
        p = users.create_profile(c, body.name)
    except ValueError as e:
        raise HTTPException(400, str(e)) from None
    from .. import context
    if context.settings.output_ready():  # (else the mover makes it when the drive is back)
        users.folder(context.settings.scan_dirs[0], p).mkdir(parents=True, exist_ok=True)
    return _profile_out(c, p, w)


class LinkIn(BaseModel):
    user_id: int
    on: bool


@router.put("/api/profiles/{pid}/users", response_model=S.Ok, dependencies=[may.root])
def link(pid: int, body: LinkIn):
    """Give a shared space to a user, or take it back."""
    root_only()
    c = db.connect()
    p = c.execute("SELECT * FROM profiles WHERE id = ?", (pid,)).fetchone()
    if not p:
        raise HTTPException(404, "That space no longer exists.")
    try:
        users.link(c, dict(p), _user(c, body.user_id), body.on)
    except ValueError as e:
        raise HTTPException(400, str(e)) from None
    return {"ok": True}
