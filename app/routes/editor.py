"""The video editor (editor/, a service of its own that ./shelf runs beside the API). The page reaches it only through
here: ComfyShelf's sign-in guards it, and the editor itself answers on this machine alone, asking ComfyShelf's key.

ComfyShelf's rules are kept here, the editor knowing nothing of them:
- each space edits its own projects: the editor is told the request's space, and shows it nothing of another's;
- a project uses only media of its own space: a request naming another space's file is refused;
- an export or a saved frame is filed into the space of whoever asked for it (its staging folder, which the watcher
  files from).

The editor names media "<folder>:<path in it>"; its folder "output" is ComfyShelf's output folder.
"""
from __future__ import annotations

import asyncio
import contextlib
import functools
import http.client
import json
import os
import socket
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path, PurePosixPath

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse

from .. import config, context, db, may, shelf_token, users

router = APIRouter(dependencies=[may.member])
OUTPUT = "output"   # the editor's name for the output folder (REEL_FOLDERS in docker-compose.yml)
PASSED = {"content-type", "cache-control", "content-length"}
TIMEOUT_S = 300     # a frame or a preview section can take a few seconds to render
WAITING = ThreadPoolExecutor(64, "editor")  # threads that wait for the editor: its own, so a slow render or open event streams hold up nothing else
DELIVERS = {"export", "frames"}  # the editor's requests that hand a file over (POST .../export, POST .../frames)


def _root() -> Path:
    return context.settings.scan_dirs[0]


def _staged() -> Path:
    """The folder the staging folder is in. The editor sees the staging folder as .staging under its output folder,
    also when the output folder is elsewhere (docker-compose.yml mounts the local one there)."""
    return context.settings.staging_root


def media_of(path: str) -> str | None:
    """The editor's id for a file of the gallery, if it is in the output folder or waits in the staging folder."""
    p = Path(path).resolve()
    for root in (context.settings.staging_dir, _root()):
        try:
            rel = p.relative_to(root.resolve())
        except ValueError:
            continue
        return f"{OUTPUT}:{(Path(config.STAGING) / rel).as_posix() if root == context.settings.staging_dir else rel.as_posix()}"
    return None


def _path_of(media: str) -> str | None:
    folder, _, rel = media.partition(":")
    parts = PurePosixPath(rel).parts
    if folder != OUTPUT or not rel or ".." in parts:
        return None
    return str(_staged() / rel if parts[0] == config.STAGING else _root() / rel)


def _own(c, profile: int, media: str) -> bool:
    path = _path_of(media)
    return bool(path) and c.execute("SELECT 1 FROM images WHERE path = ? AND profile = ? LIMIT 1", (path, profile)).fetchone() is not None


def _named(value) -> set[str]:
    """Every media id a request names, wherever it is in the body."""
    if isinstance(value, str):
        return {value} if value.startswith(f"{OUTPUT}:") else set()
    if isinstance(value, dict):
        return set().union(*map(_named, value.values()))
    if isinstance(value, list):
        return set().union(*map(_named, value))
    return set()


@router.get("/api/editor-media")
def editor_media(ids: str):
    """The editor's ids for images of the gallery (ids: comma separated), those of the request's space that it can
    read: {image id: media id}."""
    c, profile = db.connect(), users.profile_id()
    wanted = [int(x) for x in ids.split(",") if x.strip().lstrip("-").isdigit()][:500]
    if not wanted:
        return {}
    rows = c.execute(f"SELECT id, path FROM images WHERE profile = ? AND id IN ({','.join('?' * len(wanted))})", (profile, *wanted))
    return {str(r["id"]): m for r in rows if (m := media_of(r["path"]))}


@router.api_route("/api/editor/{path:path}", methods=["GET", "POST", "PUT", "DELETE"], include_in_schema=False)  # the editor's own API
async def editor(path: str, request: Request):
    """Anything for the editor's own API (/api/editor/v1/...), passed on with the request's space."""
    c, profile = db.connect(), users.profile_id()
    body = await request.body()
    named = _named(json.loads(body)) if body and request.headers.get("content-type", "").startswith("application/json") else set()
    named |= _named(list(urllib.parse.parse_qs(request.url.query).get("id", [])))
    if any(not _own(c, profile, m) for m in named):
        raise HTTPException(404, "That file is not in your gallery.")
    if request.method == "POST" and PurePosixPath(path).name in DELIVERS:  # filed into the space of whoever asked
        slug = c.execute("SELECT slug FROM profiles WHERE id = ?", (profile,)).fetchone()["slug"]
        body = json.dumps({**json.loads(body or b"{}"), "folder": f"{config.STAGING}/{slug}"}).encode()
    url = urllib.parse.urlsplit(os.environ.get("EDITOR_URL", "http://127.0.0.1:8867"))
    conn = http.client.HTTPConnection(url.hostname, url.port, timeout=TIMEOUT_S)
    token = shelf_token.headers().get(shelf_token.HEADER)
    headers = {"X-Reel-Space": str(profile), **({"Authorization": f"Bearer {token}"} if token else {}),
               **({"Content-Type": "application/json"} if body else {})}
    target = "/" + path + (f"?{request.url.query}" if request.url.query else "")
    ask = functools.partial(asyncio.get_running_loop().run_in_executor, WAITING)
    try:
        await ask(functools.partial(conn.request, request.method, target, body or None, headers))
        line = conn.sock  # (the answer takes it over)
        answer = await ask(conn.getresponse)
    except OSError:
        conn.close()
        raise HTTPException(503, "The video editor is not running. Start ComfyShelf again with ./shelf.") from None

    async def stream():  # as it comes: a file, or the event stream
        try:
            while chunk := await ask(answer.read1, 65536):
                yield chunk
        finally:  # the page closed it, maybe: the thread waiting for the editor's next event is let go, not left there
            with contextlib.suppress(OSError):
                line.shutdown(socket.SHUT_RDWR)
            answer.close()
            conn.close()
    return StreamingResponse(stream(), status_code=answer.status,
                             headers={k: v for k, v in answer.getheaders() if k.lower() in PASSED})
