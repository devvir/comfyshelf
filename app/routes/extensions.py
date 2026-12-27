"""Extensions (app/extensions): the list, for the page to run theirs, and Settings > Extensions, where root installs,
switches and removes them."""
from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from .. import containers, db, extensions, may
from .. import schemas as S
from ..extensions import installing
from .attributes import changed

router = APIRouter(dependencies=[may.anyone])


def _shown(e: extensions.Extension) -> dict:
    runs = e.on and e.error is None
    f = e.dir / "page.js"
    at, why = containers.state(e)
    return {"containers": at, "containers_error": why, "id": e.id, "label": e.label, "version": e.version, "description": e.description, "shipped": e.shipped, "enabled": e.on, "error": e.error, "requires": list(e.requires), "uses": list(e.uses),
            "page": f"/api/extensions/{e.id}/page.js?v={f.stat().st_mtime_ns:x}" if runs and e.page else None,
            "needs": [{"name": f"{e.id}:{k}", "label": str(n.get("for") or e.label), "optional": bool(n.get("optional"))} for k, n in e.needs.items()] if runs else [],
            "docs": [f"/api/extensions/{e.id}/docs/{d.relative_to(e.dir / 'docs').as_posix()}?v={d.stat().st_mtime_ns:x}" for d in _docs(e)] if runs else []}


@router.get("/api/extensions/{id}/chunks/{name}")
def chunk(id: str, name: str):
    """A part of an extension's page code that page.js loads later. Its name changes with it."""
    e = next((e for e in extensions.every() if e.id == id and e.on), None)
    f = e.dir / "chunks" / name if e else None
    if f is None or f.suffix != ".js" or not f.is_file() or f.parent.resolve() != (e.dir / "chunks").resolve():
        raise HTTPException(404, "no such page code")
    return FileResponse(f, media_type="text/javascript", headers={"Cache-Control": "private, max-age=31536000, immutable"})


DOCS = {".md": "text/markdown", ".webp": "image/webp", ".png": "image/png", ".jpg": "image/jpeg"}


def _docs(e: extensions.Extension) -> list[Path]:
    """Its pages of the documentation, and the pictures in them."""
    return sorted(f for f in (e.dir / "docs").rglob("*") if f.suffix in DOCS and f.is_file())


@router.get("/api/extensions", response_model=list[S.Extension])
def extension_list():
    """Every extension, on or off. The page runs the page code of each that has some."""
    return [_shown(e) for e in extensions.every()]


@router.get("/api/extensions/{id}/page.js")
def page(id: str):
    """An extension's page code. Its address changes with it (extension_list), so the browser keeps it."""
    e = next((e for e in extensions.every() if e.id == id and e.on), None)
    if e is None or not e.page:
        raise HTTPException(404, "no page code")
    return FileResponse(e.dir / "page.js", media_type="text/javascript", headers={"Cache-Control": "private, max-age=31536000, immutable"})


@router.get("/api/extensions/{id}/docs/{name:path}")
def documentation(id: str, name: str):
    """A page of an extension's documentation, or a picture in one."""
    e = next((e for e in extensions.every() if e.id == id and e.on), None)
    f = next((f for f in _docs(e) if f.relative_to(e.dir / "docs").as_posix() == name), None) if e else None
    if f is None:
        raise HTTPException(404, "no such page")
    return FileResponse(f, media_type=DOCS[f.suffix], headers={"Cache-Control": "private, max-age=31536000, immutable"})


class ExtensionIn(BaseModel):
    enabled: bool


@router.put("/api/extensions/{id}", response_model=list[S.Extension], dependencies=[may.root])
def switch_extension(id: str, body: ExtensionIn):
    """An extension on or off, for everyone. What it kept stays."""
    if not any(e.id == id for e in extensions.every()):
        raise HTTPException(404, "That extension is no longer installed.")
    c = db.connect()
    c.execute("INSERT INTO attribute_modules (id, enabled) VALUES (?, ?) ON CONFLICT (id) DO UPDATE SET enabled = excluded.enabled", (id, int(body.enabled)))
    c.commit()
    changed()
    containers.set_up(id)
    return extension_list()


def _installed(data: bytes) -> dict:
    try:
        id = installing.install(data)
    except ValueError as e:
        raise HTTPException(400, str(e)) from None
    changed()
    containers.set_up(id)
    e = next(e for e in extensions.every() if e.id == id)
    if e.error:
        raise HTTPException(400, f"{e.label} is installed but does not run. {e.error}")
    return {"id": id}


@router.post("/api/extensions/install", response_model=S.Defined, dependencies=[may.root])
async def install_extension(request: Request):
    """An extension from its .zip (the request's body): its code runs in the app."""
    if request.headers.get("content-type", "").split(";")[0].strip() not in ("application/zip", "application/x-zip-compressed", "application/octet-stream"):
        raise HTTPException(415, "An extension is sent as a .zip file.")
    return _installed(await request.body())


class FetchIn(BaseModel):
    url: str


@router.post("/api/extensions/fetch", response_model=S.Defined, dependencies=[may.root])
def fetch_extension(body: FetchIn):
    """An extension's .zip fetched from a link root gives (https only, redirects too), then installed."""
    try:
        data = installing.download(body.url)
    except ValueError as e:
        raise HTTPException(400, str(e)) from None
    except OSError as e:  # URLError and timeouts are OSErrors
        raise HTTPException(502, f"The link did not answer: {getattr(e, 'reason', e)}") from None
    return _installed(data)


@router.delete("/api/extensions/{id}", response_model=S.Ok, dependencies=[may.root])
def remove_extension(id: str):
    """An installed extension, removed. What it kept in the database stays, and is there if it is installed again."""
    if not installing.remove(id):
        raise HTTPException(404, "That extension is not installed.")
    changed()
    containers.set_up(id)
    return {"ok": True}


@router.post("/api/extensions/{id}/containers", response_model=S.Ok, dependencies=[may.root])
def set_up_containers(id: str):
    """The containers an extension brings, set up again: they could not be built or started. GET /api/extensions says how it goes."""
    if not any(e.id == id and containers.brings(e) for e in extensions.every()):
        raise HTTPException(404, "That extension has no containers.")
    containers.set_up(id)
    return {"ok": True}
