"""Films: scripts of several scenes with the same characters (app/films.py)."""
from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from .. import comfy, db, films, may, orders, users
from .. import schemas as S
from ..choosing import GenError
from ..states import IMG

router = APIRouter(dependencies=[may.anyone])


class SceneIn(BaseModel):
    id: int | None = None      # a scene the film has already
    prompt: str = Field(max_length=7000)
    seconds: float = Field(gt=0, le=60)
    seed: int | None = None    # None: as it was, else random
    again: bool = False        # made again with another seed, though nothing changed


class FilmIn(BaseModel):
    id: int | None = None      # a film to change; None: a new one
    title: str = Field("", max_length=200)
    path: str
    pictures: list[int] = Field(min_length=1, max_length=20)
    common: str = Field("", max_length=4000)
    music: bool = False
    keep: bool = False
    settings: dict[str, Any] = {}
    scenes: list[SceneIn]
    front: bool = False


def _video(v: dict | None) -> dict | None:
    return v and {"id": v["id"], "thumb": db.media_url("thumb", v["id"], v["sha256"]), "file": db.media_url("file", v["id"], v["sha256"])}


def _present(c, ids: list[int]) -> dict[int, Any]:
    return {r["id"]: r for r in c.execute(f"SELECT id, sha256 FROM images WHERE missing = {IMG.PRESENT} AND id IN ({','.join('?' * len(ids))})", ids)} if ids else {}


def _film(c, fid: int) -> dict:
    f = films.get(c, fid, users.profile_id())
    if f is None:
        raise HTTPException(404, "That film no longer exists.")
    told, ids = films.scenes(c, fid), json.loads(f["pictures"])
    here = _present(c, [*ids, *([f["video"]] if f["video"] else [])])
    made = here.get(f["video"])
    ready = len(told) > 1 and all(s["state"] == "done" for s in told)
    return {"id": f["id"], "title": f["title"], "path": f["path"], "common": f["common"], "music": bool(f["music"]), "keep": bool(f["keep"]), "settings": json.loads(f["settings"]),
            "pictures": [{"id": i, "thumb": db.media_url("thumb", i, here[i]["sha256"]) if i in here else None} for i in ids],
            "scenes": [{**{k: s[k] for k in ("id", "prompt", "seconds", "seed", "state", "error", "job")}, "video": _video(s["video"])} for s in told],
            "video": _video(dict(made)) if made else None, "error": f["error"],
            "joining": ready and not f["error"] and (not f["video"] or f["joined"] != json.dumps([s["video"]["sha256"] for s in told]))}


@router.get("/api/films", response_model=list[S.FilmListed])
def listed():
    """The space's films, the last changed first."""
    c, out = db.connect(), []
    for f in c.execute("SELECT * FROM films WHERE profile = ? ORDER BY changed_at DESC", (users.profile_id(),)).fetchall():
        told, here = films.scenes(c, f["id"]), _present(c, [f["video"]] if f["video"] else [])
        seen = here.get(f["video"]) or next((s["video"] for s in told if s["video"]), None)
        out.append({"id": f["id"], "title": f["title"], "scenes": len(told), "done": sum(s["state"] == "done" for s in told), "failed": sum(s["state"] in ("failed", "none") for s in told),
                    "changed_at": f["changed_at"], "thumb": db.media_url("thumb", seen["id"], seen["sha256"]) if seen else None, "video": f["video"] if f["video"] in here else None})
    return out


@router.get("/api/films/{fid}", response_model=S.Film)
def one(fid: int):
    return _film(db.connect(), fid)


@router.post("/api/films", response_model=S.FilmSaved, dependencies=[may.adds])
def save(body: FilmIn):
    """The script stored, and the scenes that are new, changed or without a video queued. The film is joined once every
    scene is there."""
    from .applying import takes_scenes
    c = db.connect()
    try:
        takes_scenes(body.path, len(body.pictures))
        fid, make = films.save(c, users.profile_id(), body.model_dump(exclude={"id", "front"}), body.id)
        queued = orders.ask(c, films.KIND, make, {"film": fid}, body.front) if make else orders.NOTHING
    except (GenError, ValueError) as e:
        raise HTTPException(422, str(e)) from None
    except comfy.ComfyError as e:
        raise HTTPException(503, str(e)) from None
    films.wake()  # (scenes only taken out or put in another order: the film is joined from those there are)
    return {"film": _film(c, fid), "queued": queued}


@router.delete("/api/films/{fid}", response_model=S.Ok, dependencies=[may.adds])
def delete(fid: int):
    """The script deleted. Its videos stay in the gallery."""
    if not films.delete(db.connect(), fid, users.profile_id()):
        raise HTTPException(404, "That film no longer exists.")
    return {"ok": True}
