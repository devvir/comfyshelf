"""Importing another ComfyShelf into this one (notes/design/import.md, app/importing). Root's alone. Each stage runs on
its own thread: a request starts it and answers at once; the page follows it through the "import.changed" event."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException

from .. import importing, may
from .. import schemas as S

router = APIRouter(dependencies=[may.root])


@router.get("/api/import", response_model=S.ShelfImportState | None)
def where():
    return importing.public(importing.state())


@router.post("/api/import/check", response_model=S.ShelfImportState)
def check(body: S.ShelfImportCheck):
    try:
        return importing.public(importing.check(body.address, body.password))
    except importing.Busy as e:
        raise HTTPException(409, str(e)) from None


@router.put("/api/import/choices", response_model=S.ShelfImportState)
def choose(body: S.ShelfImportChoose):
    try:
        return importing.public(importing.choose(body.choices, body.answers, body.into))
    except ValueError as e:
        raise HTTPException(400, str(e)) from None


@router.post("/api/import/start", response_model=S.ShelfImportState)
def start():
    try:
        return importing.public(importing.start())
    except importing.Busy as e:
        raise HTTPException(409, str(e)) from None
    except ValueError as e:
        raise HTTPException(400, str(e)) from None


@router.post("/api/import/stop", response_model=S.ShelfImportState | None)
def stop():
    return importing.public(importing.stop())


@router.delete("/api/import", response_model=S.Ok)
def forget():
    try:
        importing.forget()
    except importing.Busy as e:
        raise HTTPException(409, str(e)) from None
    return {"ok": True}
