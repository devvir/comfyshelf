"""The machine's load and disks, and the output folder's state, for the status bar."""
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


@router.get("/api/library/output", response_model=S.OutputFolder)
def output_state():
    """The output folder: where it is ("" inside ComfyShelf's data), whether its drive is there, the new files waiting
    for it, and the folder Settings names while it is being applied (with why it could not be, if so)."""
    from .. import db, output_folder
    return output_folder.state(db.connect())
