"""Another ComfyShelf importing this one reads it here (notes/design/import.md, app/export.py). Root's alone: root
sees every space. Nothing here changes anything."""
from __future__ import annotations

import tempfile
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, HTTPException
from fastapi.responses import FileResponse

from .. import export, may
from .. import schemas as S

router = APIRouter(dependencies=[may.root])


@router.get("/api/export/summary", response_model=S.ExportSummary)
def summary():
    return export.summary()


@router.get("/api/export/database")
def database(tasks: BackgroundTasks):
    """A consistent copy of the database, made now."""
    d = Path(tempfile.mkdtemp(prefix="shelf-export-"))
    p = export.database_copy(d / "comfyshelf.sqlite")
    tasks.add_task(lambda: (p.unlink(missing_ok=True), d.rmdir()))
    return FileResponse(p, media_type="application/vnd.sqlite3", filename="comfyshelf.sqlite")


@router.get("/api/export/files", response_model=S.ExportFiles)
def files(kind: str):
    if kind not in export.KINDS:
        raise HTTPException(404, f"There is no kind of file named {kind}.")
    return {"kind": kind, "files": export.files(kind)}


@router.get("/api/export/file")
def file(kind: str, path: str):
    p = export.path_of(kind, path) if kind in export.KINDS else None
    if p is None:
        raise HTTPException(404, "The file was not found.")
    return FileResponse(p)
