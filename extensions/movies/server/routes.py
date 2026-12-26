"""What the page asks: the movies, one of them, its script saved, written by a language model, made."""
from __future__ import annotations

import json
from typing import Any

from pydantic import Field

from app.extension import APIRouter, BaseModel, HTTPException, Refused, Response, database, library, may, spaces, templates, writing

from . import movies, script

router = APIRouter(dependencies=[may.anyone])


class Member(BaseModel):
    name: str = Field("", max_length=60)
    also: list[str] = []            # other names for them in the story
    what: str = Field("", max_length=30)
    look: str = Field("", max_length=400)
    voice: str = Field("", max_length=200)
    picture: int | None = None
    box: list[float] | None = Field(None, min_length=4, max_length=4)  # the part of the picture that is them: left, top, width, height, as shares of it


class Shot(BaseModel):
    text: str = Field("", max_length=4000)
    seconds: float | None = Field(None, ge=0, le=60)
    fixed: bool = False             # its length was typed


class Scene(BaseModel):
    id: int | None = None           # one the movie has already
    place: str = Field("", max_length=500)
    shots: list[Shot] = Field(default=[], max_length=30)


class Script(BaseModel):
    rev: int                        # the script it was read as
    title: str = Field("", max_length=200)
    story: str = Field("", max_length=60000)
    look: str = Field("", max_length=4000)
    language: str = "en"            # what the shots are written in: en, or the story's own
    cast: list[Member] = Field(default=[], max_length=40)
    path: str = ""
    settings: dict[str, Any] = {}
    music: bool = False
    keep: bool = False
    longest: float = script.MAX     # how long a scene may be, in seconds
    scenes: list[Scene] = []


class Begin(BaseModel):
    title: str = Field("", max_length=200)
    pictures: list[int] = Field(default=[], max_length=40)
    path: str = ""


class Make(BaseModel):
    front: bool = False
    again: list[int] = []           # scenes made again with another seed, though nothing changed


class Direct(BaseModel):
    model: str | None = None
    scene: int | None = None        # this scene alone
    wish: str = Field("", max_length=2000)


def _video(f) -> dict | None:
    return {"id": f["id"], "thumb": library.url("thumb", f), "file": library.url("file", f)} if f else None


def _face(member: dict, f) -> dict:
    """What a member's picture looks like: the part of it that is them (thumb), and all of it (file)."""
    if f is None:
        return {"thumb": None, "file": None}
    box = member.get("box")
    return {"thumb": f"/api/x/movies/faces/{f['id']}?box={','.join(map(str, box))}&v={f['sha256'][:8]}" if box else library.url("thumb", f), "file": library.url("file", f)}


def _shown(id: int) -> dict:
    m = movies.row(id)
    if m is None:
        raise HTTPException(404, "That movie no longer exists.")
    told, of = movies.scenes(m), movies.script_of(m)
    here = library.files({x["picture"] for x in of["cast"] if x.get("picture") is not None} | ({m["video"]} if m["video"] else set()))
    try:
        most = templates.of_scenes(m["path"]) if m["path"] else 9
    except Refused:
        most = 9
    out = []
    for k, s in enumerate(told, 1):
        text, _ = script.told(of, s)
        lengths = script.timed(s["shots"], m["longest"])
        out.append({"id": s["id"], "place": s["place"], "shots": [{**x, "lasts": sec} for x, sec in zip(s["shots"], lengths)], "seconds": script.length(s, m["longest"]),
                    "told": text, "who": [of["cast"][i]["name"] for i in script.who(of["cast"], s["place"], *(x["text"] for x in s["shots"]))],
                    "problem": script.problem(of, s, k, most), "state": s["state"], "stale": s["stale"], "error": s["error"], "job": s["job"], "video": _video(s["video"])})
    ready = len(told) > 1 and all(s["state"] == "done" and not s["stale"] for s in told)
    return {"id": m["id"], "rev": m["rev"], "title": m["title"], "story": m["story"], "look": m["look"], "language": m["language"], "path": m["path"], "settings": json.loads(m["settings"]),
            "music": bool(m["music"]), "keep": bool(m["keep"]), "longest": m["longest"], "cast": [{**x, **_face(x, here.get(x.get("picture")))} for x in of["cast"]],
            "scenes": out, "video": _video(here.get(m["video"])), "error": m["error"], "note": m["note"], "writing": {"scene": m["writing_scene"], "id": m["writing"], "job": (writing.answer(m["writing"], m["space"]) or {}).get("job")} if m["writing"] else None,
            "to_make": len(movies.to_make(told)), "joining": ready and not m["error"] and m["joined"] != json.dumps([s["video"]["sha256"] for s in told])}


@router.get("/movies")
def movie_list():
    """The space's movies, the last changed first."""
    out = []
    for m in database().execute("SELECT * FROM x_movies WHERE space = ? ORDER BY changed_at DESC", (spaces.current(),)).fetchall():
        told = movies.scenes(m)
        made = library.files([m["video"]]).get(m["video"]) if m["video"] else None
        cast = [x["picture"] for x in json.loads(m["cast_"]) if x.get("picture") is not None]
        seen = made or next((s["video"] for s in told if s["video"]), None) or next(iter(library.files(cast[:1]).values()), None)
        out.append({"id": m["id"], "title": m["title"], "scenes": len(told), "done": sum(s["state"] == "done" and not s["stale"] for s in told),
                    "changed_at": m["changed_at"], "thumb": library.url("thumb", seen) if seen else None, "video": made["id"] if made else None})
    return out


@router.post("/movies", dependencies=[may.adds])
def begin(body: Begin):
    return _shown(movies.new(body.title, body.pictures, body.path))


@router.get("/movies/{id}")
def one(id: int):
    return _shown(id)


@router.put("/movies/{id}", dependencies=[may.adds])
def save(id: int, body: Script):
    """The script as it is written now. 409: it was changed elsewhere since it was read."""
    try:
        said = body.model_dump()
        for x in said["cast"]:
            x["box"] = library.box(x["box"]) if x["picture"] is not None else None
        movies.save(id, said)
    except movies.Stale:
        raise HTTPException(409, "This movie was changed elsewhere. It is shown as it is now.") from None
    except Refused as e:
        raise HTTPException(422, str(e)) from None
    return _shown(id)


@router.delete("/movies/{id}", dependencies=[may.adds])
def delete(id: int):
    if not movies.delete(id):
        raise HTTPException(404, "That movie no longer exists.")
    return {"ok": True}


@router.post("/movies/{id}/make", dependencies=[may.adds])
def make(id: int, body: Make):
    """The scenes that need a video, queued. The movie is joined once every scene has one."""
    try:
        queued = movies.make(id, body.front, body.again)
    except Refused as e:
        raise HTTPException(422, str(e)) from None
    return {"movie": _shown(id), "queued": queued}


@router.post("/movies/{id}/direct", dependencies=[may.adds])
def direct(id: int, body: Direct):
    """The story written as scenes and shots by a language model (or one scene again). The movie says when it is there."""
    try:
        movies.direct(id, body.model, body.scene, body.wish)
    except Refused as e:
        raise HTTPException(422, str(e)) from None
    return _shown(id)


@router.delete("/movies/{id}/direct", dependencies=[may.adds])
def stop(id: int):
    movies.stop_writing(id)
    return _shown(id)


@router.get("/faces/{id}")
def face(id: int, box: str):
    """The part of a picture that is somebody of a cast, small."""
    try:
        part = library.box([float(x) for x in box.split(",")])
    except ValueError:
        raise HTTPException(422, "box: left, top, width and height, as shares of the picture.") from None
    try:
        return Response(library.part(library.file(id), part or (0, 0, 1, 1)), media_type="image/webp", headers={"Cache-Control": "private, max-age=31536000, immutable"})
    except OSError:
        raise HTTPException(404, "The picture could not be read.") from None


@router.get("/writers")
def writers():
    """The language models there are to write with, the most able first."""
    return writing.models()


@router.get("/videos")
def videos():
    """The movie each video is, or is a scene of: {video id: movie id}. For the menu of a video in the gallery."""
    out: dict[int, int] = {}
    rows = database().execute("SELECT s.job, s.movie FROM x_movie_scenes s JOIN x_movies m ON m.id = s.movie WHERE m.space = ? AND s.job IS NOT NULL", (spaces.current(),)).fetchall()
    of = {r["job"]: r["movie"] for r in rows}
    out.update({f["id"]: of[job] for job, f in library.made_by(of).items()})
    out.update({r["video"]: r["id"] for r in database().execute("SELECT id, video FROM x_movies WHERE space = ? AND video IS NOT NULL", (spaces.current(),))})
    return out
