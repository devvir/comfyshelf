"""The editor over HTTP (version 1). Built around an `Editor` by `build`; it adds nothing but transport: every rule
lives in the domain and the service.

Errors: 404 for an unknown project, job or media; 409 when a `revision` is stale (with the project as it is now);
422 for an edit that cannot be made (with a sentence for the person editing).
"""
import asyncio
import json
import os
import queue
from fractions import Fraction
from typing import Any, Callable

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse, StreamingResponse
from pydantic import BaseModel

from .domain.codec import encode
from .domain.errors import EditError
from .service import Conflict, Editor, NotFound


class NewProject(BaseModel):
    name: str = "Untitled"
    width: int | None = None
    height: int | None = None
    rate: str | None = None
    sources: list[str] = []


class Edits(BaseModel):
    edits: list[dict[str, Any]]
    revision: int | None = None
    label: str | None = None


class Revision(BaseModel):
    revision: int | None = None


class Export(BaseModel):
    name: str | None = None
    folder: str = ""   # where in the delivery folder the file goes; the host may decide it for the person


class SaveFrame(BaseModel):
    at: int
    folder: str = ""   # where in the delivery folder the picture goes; the host may decide it for the person


class Shots(BaseModel):
    clip: str
    sensitivity: float = 0.5


SPACE = "X-Reel-Space"
MOST_SOUND = 200 * 1024 * 1024  # bytes of a sound brought


def build(editor: Editor, listen: Callable[[], queue.Queue], stop: Callable[[queue.Queue], None], *, token: str | None = None) -> FastAPI:
    """The HTTP app. `listen`/`stop` subscribe to the editor's events (for the event stream). With a token, every
    request must carry it as `Authorization: Bearer <token>`. A request's space is its X-Reel-Space header (none: "");
    it sees only that space's projects, jobs and events."""

    def auth(request: Request) -> None:
        if token and request.headers.get("authorization") != f"Bearer {token}":
            raise HTTPException(401, "This request needs the editor's token.")

    app = FastAPI(title="Reel video editor", version="1", dependencies=[Depends(auth)])

    def space(request: Request) -> str:
        return request.headers.get(SPACE, "")

    @app.exception_handler(EditError)
    async def _edit(request, e: EditError):
        return JSONResponse({"detail": str(e)}, 422)

    @app.exception_handler(NotFound)
    async def _missing(request, e: NotFound):
        return JSONResponse({"detail": "Not found."}, 404)

    @app.exception_handler(Conflict)
    async def _conflict(request, e: Conflict):
        return JSONResponse({"detail": str(e), "current": e.current}, 409)

    @app.get("/v1/capabilities")
    def capabilities():
        return editor.capabilities()

    @app.get("/v1/projects")
    def projects(sp: str = Depends(space)):
        return editor.all(space=sp)

    @app.post("/v1/projects")
    def create(body: NewProject, sp: str = Depends(space)):
        return editor.create(body.name, width=body.width, height=body.height, rate=body.rate, sources=body.sources, space=sp)

    @app.get("/v1/projects/{pid}")
    def get(pid: str, sp: str = Depends(space)):
        return editor.get(pid, space=sp)

    @app.delete("/v1/projects/{pid}", status_code=204)
    def delete(pid: str, sp: str = Depends(space)):
        editor.delete(pid, space=sp)

    @app.post("/v1/projects/{pid}/edits")
    def edit(pid: str, body: Edits, sp: str = Depends(space)):
        return editor.edit(pid, body.edits, revision=body.revision, label=body.label, space=sp)

    @app.post("/v1/projects/{pid}/undo")
    def undo(pid: str, body: Revision, sp: str = Depends(space)):
        return editor.undo(pid, revision=body.revision, space=sp)

    @app.post("/v1/projects/{pid}/redo")
    def redo(pid: str, body: Revision, sp: str = Depends(space)):
        return editor.redo(pid, revision=body.revision, space=sp)

    @app.get("/v1/projects/{pid}/preview.m3u8")
    def playlist(pid: str, width: int = 640, sp: str = Depends(space)):
        return PlainTextResponse(editor.playlist(pid, width, space=sp), media_type="application/vnd.apple.mpegurl",
                                 headers={"Cache-Control": "no-store"})

    @app.get("/v1/projects/{pid}/sections/{key}.ts")
    def section(pid: str, key: str):  # named by what it shows: a player may keep it for good
        return FileResponse(editor.section(key), media_type="video/mp2t", headers={"Cache-Control": "private, max-age=31536000, immutable"})

    @app.get("/v1/projects/{pid}/frames/{at}.jpg")
    def frame(pid: str, at: int, width: int = 640, sp: str = Depends(space)):
        return FileResponse(editor.frame(pid, at, width, space=sp), media_type="image/jpeg", headers={"Cache-Control": "no-store"})

    @app.post("/v1/projects/{pid}/export")
    def export(pid: str, body: Export, sp: str = Depends(space)):
        return editor.export(pid, body.name, body.folder, space=sp)

    @app.post("/v1/projects/{pid}/frames")
    def save_frame(pid: str, body: SaveFrame, sp: str = Depends(space)):
        return editor.save_frame(pid, body.at, body.folder, space=sp)

    @app.post("/v1/projects/{pid}/shots")
    def shots(pid: str, body: Shots, sp: str = Depends(space)):
        return editor.find_shots(pid, body.clip, body.sensitivity, space=sp)

    @app.get("/v1/jobs")
    def jobs(sp: str = Depends(space)):
        return editor.jobs(space=sp)

    @app.get("/v1/jobs/{jid}")
    def job(jid: str, sp: str = Depends(space)):
        return editor.job(jid, space=sp)

    @app.post("/v1/jobs/{jid}/cancel")
    def cancel(jid: str, sp: str = Depends(space)):
        return editor.cancel(jid, space=sp)

    @app.get("/v1/media/facts")
    def facts(id: str):
        return encode(editor.facts(id))

    @app.get("/v1/media/still")
    def still(id: str, at: str = "0", width: int = 160):
        return FileResponse(editor.still(id, Fraction(at), width), media_type="image/jpeg",
                            headers={"Cache-Control": "private, max-age=31536000, immutable"})

    @app.get("/v1/media/peaks")
    def peaks(id: str, per_second: int = 20):
        return editor.peaks(id, max(1, min(per_second, 100)))

    @app.get("/v1/sounds")
    def sounds(sp: str = Depends(space)):
        return editor.sounds(space=sp)

    @app.post("/v1/sounds")
    async def add_sound(request: Request, name: str, sp: str = Depends(space)):  # the file itself is the request's body
        location, size = editor.media.scratch(os.path.splitext(name)[1][:8]), 0
        try:
            with open(location, "wb") as f:
                async for chunk in request.stream():
                    size += len(chunk)
                    if size > MOST_SOUND:
                        raise HTTPException(413, f"A sound can be at most {MOST_SOUND // 1024 ** 2} MB.")
                    f.write(chunk)
            return await asyncio.to_thread(editor.add_sound, name, location, space=sp)
        finally:
            if os.path.exists(location):  # refused: not kept
                os.remove(location)

    @app.delete("/v1/sounds", status_code=204)
    def remove_sound(id: str, sp: str = Depends(space)):
        editor.remove_sound(id, space=sp)

    @app.get("/v1/sounds/file")
    def sound(id: str, sp: str = Depends(space)):
        return FileResponse(editor.sound(id, space=sp), headers={"Cache-Control": "private, max-age=3600"})

    @app.get("/v1/events")
    async def events(request: Request, sp: str = Depends(space)):
        q = listen()

        async def stream():
            try:
                yield ": open\n\n"
                while not await request.is_disconnected():
                    try:
                        topic, data = await asyncio.to_thread(q.get, True, 15)
                    except queue.Empty:
                        yield ": still here\n\n"
                        continue
                    if data.get("space", "") != sp:  # another space's project or job
                        continue
                    data = {k: v for k, v in data.items() if k != "space"}
                    yield f"event: {topic}\ndata: {json.dumps(data)}\n\n"
            finally:
                stop(q)
        return StreamingResponse(stream(), media_type="text/event-stream", headers={"Cache-Control": "no-store"})

    return app
