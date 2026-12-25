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
        raise HTTPException(409, "No model folder is an archive or a backup. Set one in Library > Models > Folders.")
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


class NameIn(BaseModel):
    name: str  # a folder in the store that holds a models folder copied whole


@router.post("/api/archive/tidy", response_model=S.Ok, dependencies=[may.root])
def tidy(body: NameIn):
    """A models folder copied whole into the store, moved into place by the worker (a put)."""
    archive.tidy(body.name)
    return {"ok": True}


class SettleIn(BaseModel):
    name: str   # the folder in the store holding a models folder copied whole
    rel: str    # a file in it that differs from the store's file of the same name
    keep: str   # store: delete this copy; this: it replaces the store's file


@router.post("/api/archive/settle", response_model=S.Ok, dependencies=[may.root])
def settle(body: SettleIn):
    """One file in a models folder copied into the store, settled: the store's copy kept, or this one put in its
    place (a rename on the same drive: done here)."""
    archive.settle(db.connect(), body.name, body.rel, body.keep)
    return {"ok": True}


@router.post("/api/archive/delete", response_model=S.Ok, dependencies=[may.root])
def delete(body: RelsIn):
    """Damaged stored files deleted (a few file deletions: done here)."""
    from fastapi import HTTPException
    if not archive.reachable():
        raise HTTPException(409, f"{archive.store_name()[0].upper()}{archive.store_name()[1:]} cannot be reached.")
    archive.delete_stored(db.connect(), body.rels)
    return {"ok": True}


@router.post("/api/archive/dismiss", response_model=S.Ok, dependencies=[may.root])
def dismiss(body: RelsIn):
    archive.dismiss(db.connect(), body.rels)
    return {"ok": True}
