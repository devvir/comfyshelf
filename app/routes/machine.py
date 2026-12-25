"""The machine's load, for the top bar."""
from __future__ import annotations

from fastapi import APIRouter

from .. import disks, machine, may, prefs
from .. import schemas as S

router = APIRouter(dependencies=[may.anyone])


@router.get("/api/machine", response_model=S.MachineLoad)
def load():
    """As last read (the events say each new read). on: the setting; off, nothing is read."""
    on = bool(prefs.now().comfy.machine.load)
    return {"on": on, **((machine.last or machine.read() or {}) if on else {})}


@router.get("/api/machine/disks", response_model=list[S.Disk])
def disk_space():
    """The disks ComfyShelf uses, one per disk however many of its folders are on it (the events say each change)."""
    return disks.last if disks.last is not None else disks.read()
