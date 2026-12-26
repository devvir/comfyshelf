"""The video editor (service/, a program of its own that ./shelf runs beside ComfyShelf). The page reaches it only through
here: ComfyShelf's sign-in guards it, and the editor itself answers on this machine alone, asking ComfyShelf's key.

ComfyShelf's rules are kept here, the editor knowing nothing of them:
- each space edits its own projects: the editor is told the request's space, and shows it nothing of another's;
- a project uses only media of its own space: a request naming another space's file is refused;
- sounds people bring are kept by the editor, each space's apart: another's is refused;
- an export or a saved frame is filed into the space of whoever asked for it (put where new files wait).

The editor names media "<folder>:<path in it>"; its folder "output" is ComfyShelf's output folder, with the folder new
files wait in as .staging under it, also when the output folder is elsewhere (compose.yml mounts it there).
"""
from __future__ import annotations

import json
import urllib.parse
from pathlib import Path, PurePosixPath

from app.extension import APIRouter, HTTPException, Request, forward, library, may, spaces

router = APIRouter(dependencies=[may.member])
OUTPUT, SOUNDS, ARRIVING = "output", "sounds", ".staging"  # the editor's names for them (REEL_FOLDERS in compose.yml)
DELIVERS = {"export", "frames"}  # the editor's requests that hand a file over (POST .../export, POST .../frames)
MOST = 200 * 1024 * 1024  # bytes of a request: a piece of music brought
AWAY = "The video editor is not running. Settings > Extensions says why."


def media_of(path: str) -> str | None:
    """The editor's id for a file of the gallery, if it is in the output folder or waits to be filed."""
    p, (output, waiting) = Path(path).resolve(), library.folders()
    for root, under in ((waiting, Path(ARRIVING)), (output, Path())):
        try:
            return f"{OUTPUT}:{(under / p.relative_to(root.resolve())).as_posix()}"
        except ValueError:
            continue
    return None


def _path_of(media: str) -> Path | None:
    folder, _, rel = media.partition(":")
    parts, (output, waiting) = PurePosixPath(rel).parts, library.folders()
    if folder != OUTPUT or not rel or ".." in parts:
        return None
    return waiting.joinpath(*parts[1:]) if parts[0] == ARRIVING else output / rel


def _own(media: str) -> bool:
    if media.startswith(f"{SOUNDS}:"):  # one of those the editor keeps, in a folder for each space
        return media.startswith(f"{SOUNDS}:{spaces.current()}/")
    path = _path_of(media)
    return path is not None and library.has(path)


def _named(value) -> set[str]:
    """Every media id a request names, wherever it is in the body."""
    if isinstance(value, str):
        return {value} if value.startswith((f"{OUTPUT}:", f"{SOUNDS}:")) else set()
    if isinstance(value, dict):
        return set().union(*map(_named, value.values()))
    if isinstance(value, list):
        return set().union(*map(_named, value))
    return set()


@router.get("/media")
def media_ids(ids: str) -> dict[str, str]:
    """The editor's ids for files of the gallery (ids: comma separated), those of the request's space that it can read:
    {file id: media id}."""
    wanted, space = [int(x) for x in ids.split(",") if x.strip().lstrip("-").isdigit()][:500], spaces.current()
    return {str(i): m for i, f in library.files(wanted).items() if f["profile"] == space and (m := media_of(f["path"]))}


@router.api_route("/v1/{path:path}", methods=["GET", "POST", "PUT", "DELETE"], include_in_schema=False)  # the editor's own API
async def editor(path: str, request: Request):
    """Anything for the editor's own API, passed on with the request's space."""
    if int(request.headers.get("content-length") or 0) > MOST:
        raise HTTPException(413, f"A sound can be at most {MOST // 1024 ** 2} MB.")
    body = await request.body()
    named = _named(json.loads(body)) if body and request.headers.get("content-type", "").startswith("application/json") else set()
    named |= _named(list(urllib.parse.parse_qs(request.url.query).get("id", [])))
    if not all(map(_own, named)):
        raise HTTPException(404, "That file is not in your gallery.")
    if request.method == "POST" and PurePosixPath(path).name in DELIVERS:  # filed into the space of whoever asked
        body = json.dumps({**json.loads(body or b"{}"), "folder": f"{ARRIVING}/{library.arrivals().name}"}).encode()
    kind = request.headers.get("content-type")
    return await forward(request, "editor", f"/v1/{path}", body, {"X-Reel-Space": str(spaces.current()), **({"Content-Type": kind} if body and kind else {})}, AWAY)
