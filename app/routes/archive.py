"""The model folders and the store (app/archive.py): their state, and the moves root asks for. Asking is a put: the
worker moves."""
from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel

from .. import archive, db, may
from .. import schemas as S

router = APIRouter(dependencies=[may.anyone])


@router.get("/api/archive", response_model=S.ArchiveState)
def state():
    c = db.connect()
    disk = archive.on_disk()
    out = archive.state(c)
    out["archived"] = [{"rel": r, **v, "on_disk": r in disk} for r, v in sorted(archive.archived(c).items())]
    out["kept"] = sorted(archive.kept(c))
    return out


class MoveIn(BaseModel):
    rels: list[str]   # model files under the models folder
    action: str       # archive | restore


@router.post("/api/archive/move", response_model=S.Ok, dependencies=[may.root])
def move(body: MoveIn):
    from fastapi import HTTPException
    if body.action not in (archive.ARCHIVE, archive.RESTORE):
        raise HTTPException(400, "The action is archive or restore.")
    if not archive.configured():
        raise HTTPException(409, "No model folder is an archive or a backup. Set one in Tools > Models > Folders.")
    archive.ask(db.connect(), body.rels, body.action)
    return {"ok": True}


class KeepIn(BaseModel):
    names: list[str]  # model files (their folders are left aside: a file moved is the same model)
    on: bool


@router.post("/api/archive/keep", response_model=S.Ok, dependencies=[may.root])
def keep(body: KeepIn):
    archive.keep(db.connect(), body.names, body.on)
    return {"ok": True}


class RelsIn(BaseModel):
    rels: list[str]


@router.post("/api/archive/dismiss", response_model=S.Ok, dependencies=[may.root])
def dismiss(body: RelsIn):
    archive.dismiss(db.connect(), body.rels)
    return {"ok": True}
