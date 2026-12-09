"""The settings window (the gear): every setting with its value; change one, or put it back."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from .. import may, prefs, users

from .. import schemas as S

router = APIRouter(dependencies=[may.anyone])


class PrefIn(BaseModel):
    key: str
    value: Any = None  # None: the default


@router.get("/api/prefs", response_model=list[S.Pref])
def listing():
    return prefs.listing()


YOURS = prefs.USER  # a user's own settings, kept per user (prefs.py); the rest is the system's: root's


@router.put("/api/prefs", response_model=S.PrefValue, dependencies=[may.member])
def put(body: PrefIn):
    w = users.current()
    if w and not w.root and not body.key.startswith(YOURS):
        raise HTTPException(403, "Only root can change this setting.")
    try:
        stored = prefs.put_mine(body.key, body.value)
        return {"value": prefs.shown(body.key, stored), "set": bool(stored) if prefs.secret(body.key) else None}
    except prefs.PrefError as e:
        raise HTTPException(400, str(e))
