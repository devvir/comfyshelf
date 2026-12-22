"""The machine's load, for the top bar."""
from __future__ import annotations

from fastapi import APIRouter

from .. import machine, may, prefs
from .. import schemas as S

router = APIRouter(dependencies=[may.anyone])


@router.get("/api/machine", response_model=S.MachineLoad)
def load():
    """As last read (the events say each new read). on: the setting; off, nothing is read."""
    on = bool(prefs.now().comfy.machine.load)
    return {"on": on, **((machine.last or machine.read() or {}) if on else {})}
