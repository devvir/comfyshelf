"""The settings window (the gear): every setting with its value; change one, or put it back."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from .. import prefs

router = APIRouter()


class PrefIn(BaseModel):
    key: str
    value: Any = None  # None: the default


@router.get("/api/prefs")
def listing():
    return prefs.listing()


@router.put("/api/prefs")
def put(body: PrefIn):
    try:
        return {"value": prefs.put(body.key, body.value)}
    except prefs.PrefError as e:
        raise HTTPException(400, str(e))
