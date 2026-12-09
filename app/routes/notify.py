"""Notifications (notify.py): this user's devices and the events they want; a device turning them on or off."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from .. import db, may, notify, users
from .. import schemas as S

router = APIRouter(dependencies=[may.anyone])


def _me() -> int:
    w = users.current()
    if not w or w.guest:
        raise HTTPException(403, "The guest gets no notifications.")
    return w.user["id"]


@router.get("/api/notify", response_model=S.NotifyState)
def state():
    """The key a device needs to turn them on, whether root allows them, this user's events and devices."""
    me = _me()
    c = db.connect()
    mine = notify.choices(c, me)
    return {"key": notify.public_key(), "allowed": notify.allowed(),
            "events": [{"id": k, "label": e.label, "on": mine[k]} for k, e in notify.EVENTS.items()],
            "devices": [{"id": d["id"], "name": d["name"] or "A device", "endpoint": d["endpoint"], "at": d["at"], "last_ok": d["last_ok"]}
                        for d in notify.devices(c, me)]}


class EventIn(BaseModel):
    on: bool


@router.put("/api/notify/events/{event}", response_model=S.Ok)
def choose(event: str, body: EventIn):
    try:
        notify.choose(db.connect(), _me(), event, body.on)
    except KeyError:
        raise HTTPException(404, "no such event") from None
    return {"ok": True}


class Keys(BaseModel):
    p256dh: str
    auth: str


class DeviceIn(BaseModel):
    endpoint: str
    keys: Keys
    name: str = ""


@router.post("/api/notify/devices", response_model=S.Ok)
def add(body: DeviceIn, request: Request):
    """This device: notifications on (what its browser's PushManager gave)."""
    if not notify.allowed():
        raise HTTPException(403, "Root has turned notifications off.")
    site = request.headers.get("x-forwarded-host") or request.headers.get("host") or ""
    try:
        notify.add_device(db.connect(), _me(), body.endpoint, body.keys.p256dh, body.keys.auth, body.name, site)
    except ValueError as e:
        raise HTTPException(400, str(e)) from None
    return {"ok": True}


@router.delete("/api/notify/devices/{id}", response_model=S.Ok)
def remove(id: int):
    if not notify.remove_device(db.connect(), _me(), id):
        raise HTTPException(404, "no such device")
    return {"ok": True}


@router.post("/api/notify/test", response_model=S.NotifyTest)
def test():
    """A notification to each of your devices."""
    return {"devices": notify.test(db.connect(), _me())}
