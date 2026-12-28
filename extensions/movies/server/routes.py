"""What the page asks: the movies, one of them, its script saved, written by a language model, made."""
from __future__ import annotations

import json
from typing import Any

from pydantic import Field

from app.extension import APIRouter, BaseModel, HTTPException, Refused, Response, database, library, may, spaces, templates, writing

from . import camera, makers, movies, people, script, sense, words, writer

router = APIRouter(dependencies=[may.anyone])


class Member(BaseModel):
    name: str = Field("", max_length=60)
    also: list[str] = []            # other names for them in the story
    kind: str = Field("", pattern="^(person|place|thing|)$")  # of the cast, a place, or a thing (script.kind_of); "": told by what it is, as before they were told apart
    what: str = Field("", max_length=30)
    look: str = Field("", max_length=400)
    voice: str = Field("", max_length=200)
    picture: int | None = None
    cut: str = Field("", max_length=5)  # cut out of the picture, so what is behind them is not used: "yes", "no", or "" (yes but for a place)
    box: list[float] | None = Field(None, min_length=4, max_length=4)  # the part of the picture that is them: left, top, width, height, as shares of it


class Shot(BaseModel):
    text: str = Field("", max_length=4000)
    seconds: float | None = Field(None, ge=0, le=60)
    fixed: bool = False             # its length was typed
    size: str = Field("", max_length=80)     # one of camera.py's, or words of its own
    angle: str = Field("", max_length=80)
    move: str = Field("", max_length=200)
    into: str = Field("", max_length=80)     # how it begins
    sound: str = Field("", max_length=300)   # what is heard besides the voices


class Scene(BaseModel):
    id: int | None = None           # one the movie has already
    place: str = Field("", max_length=500)
    about: str = Field("", max_length=2000)  # what happens in it
    around: str = Field("", max_length=1000)  # who and what else is there, and what they do meanwhile
    seconds: float | None = Field(None, ge=0, le=120)  # as planned
    still: int | None = None        # the picture it starts from
    own: str | None = Field(None, max_length=20000)  # what the video model reads, in its maker's words; none: worked out from the script
    seed: int | None = Field(None, ge=0, le=2**63 - 1)  # none: as it is
    shots: list[Shot] = Field(default=[], max_length=30)


class Brief(BaseModel):
    """What the user says of the movie. "custom": the words beside it, in place of one from the list."""
    kind: str = Field("", max_length=40)
    kind_text: str = Field("", max_length=1000)
    style: str = Field("", max_length=40)
    style_text: str = Field("", max_length=1000)
    tone: str = Field("", max_length=4000)
    seconds: float | None = Field(None, ge=1, le=1800)  # how long the movie is to be, about; none: as its story needs
    pace: str = Field("", max_length=20)
    pace_text: str = Field("", max_length=500)
    freedom: str = Field("", max_length=20)
    speech: str = Field("", max_length=40)              # the language people speak; none: the story's
    shape: str = Field("", max_length=20)
    shape_text: str = Field("", max_length=20)
    rules: str | None = Field(None, max_length=2000)    # what is said in every scene without saying (sense.py); none: the usual
    help: str = Field("", max_length=10)                # how much the writer is told of the craft: "" (by its size), full or light
    texts: dict[str, dict[str, str]] = {}               # what this movie says otherwise of the space's texts (words.py): {"set/entry": {field: text}}
    scenes: str = Field("", max_length=10)              # where its scenes are once it is finished: "" a part of it only, or "gallery" there too
    movie_tags: list[str] = Field(default=movies.TAGS["movie_tags"], max_length=30)  # given to the movie
    scene_tags: list[str] = Field(default=movies.TAGS["scene_tags"], max_length=30)  # and to each of its scenes
    templates: dict[str, str] = {}                      # the templates its scenes are made with, in place of the model's own: refs, words, still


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
    brief: Brief = Brief()
    official: bool = False          # scenes are told in the video model's own format, when it has one
    scenes: list[Scene] = []


class Begin(BaseModel):
    title: str = Field("", max_length=200)
    pictures: list[int] = Field(default=[], max_length=40)
    path: str = ""


class Make(BaseModel):
    front: bool = False
    again: list[int] = []           # only these scenes; one that has its video is made with another seed


class Direct(BaseModel):
    what: str = "movie"             # writer.WHATS
    model: str | None = None
    scene: int | None = None        # for "scene"
    wish: str = Field("", max_length=2000)


def _video(f) -> dict | None:
    """artifact: it is a part of the movie, and its id the artifact's."""
    return {"id": f["id"], "thumb": library.url("thumb", f), "file": library.url("file", f), "artifact": "artifact" in f.keys()} if f else None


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
    here = library.files({x["picture"] for x in of["cast"] if x.get("picture") is not None} | {s["still"] for s in told if s["still"]} | ({m["video"]} if m["video"] else set()))
    maker = makers.of(m["path"])[0]
    asked = people.unanswered(here)
    out, uses, cuts = [], [], False
    for k, s in enumerate(told, 1):
        how = movies.recipe(m, s, of)
        uses.append(how["path"])
        cuts |= bool(how["alone"])
        lengths = script.timed(s["shots"], of["longest"], of["least"])
        still = here.get(s["still"])
        out.append({"id": s["id"], "place": s["place"], "about": s["about"], "around": s["around"], "planned": s["seconds"], "still": s["still"], "still_thumb": library.url("thumb", still) if still else None,
                    "shots": [{**x, "lasts": sec} for x, sec in zip(s["shots"], lengths)], "seconds": how["seconds"],
                    "told": how["text"], "who": [of["cast"][i]["name"] for i in script.who(of["cast"], s["place"], *(x["text"] for x in s["shots"]))],
                    "problem": movies.problem(m, of, s, k), "advice": movies.advice(m, of, s), "state": s["state"], "stale": s["stale"], "error": s["error"], "job": s["job"], "own": s["own"], "seed": s["seed"], "video": _video(s["video"] or s["earlier"]), "old": not s["video"] and bool(s["earlier"])})
    ready = len(told) > 1 and all(s["state"] == "done" and not s["stale"] for s in told)
    return {"id": m["id"], "rev": m["rev"], "title": m["title"], "story": m["story"], "look": m["look"], "language": m["language"], "path": m["path"], "settings": json.loads(m["settings"]),
            "music": bool(m["music"]), "keep": bool(m["keep"]), "longest": m["longest"], "brief": {**Brief().model_dump(), **of["brief"]}, "official": of["official"], "every": script.kind_says(of),
            "cast": [{**x, "kind": script.kind_of(x), **_face(x, here.get(x.get("picture")))} for x in of["cast"]], "scenes": out, "video": _video(here.get(m["video"])), "error": m["error"], "note": m["note"],
            "maker": maker.id, "cuts": cuts, "uses": sorted(set(uses)) or [m["path"]] if m["path"] else [], "asks": writer.asks(m["id"]), "review": json.loads(m["review"]) if m["review"] else None,
            "unknown": [{"id": i, "thumb": library.url("thumb", here[i]), "file": library.url("file", here[i])} for i in here if i in asked and i != m["video"]],
            "back": next((v["why"] for v in movies.versions(m["id"])), None),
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


@router.post("/movies/{id}/copy", dependencies=[may.adds])
def copy(id: int):
    """Another movie, written as this one is and with nothing made yet."""
    new = movies.copy(id)
    if new is None:
        raise HTTPException(404, "That movie no longer exists.")
    return _shown(new)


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
    """Something asked of a language model: the whole movie from its story, its plan, one scene, a change, a look over it, a
    story (writer.WHATS). The movie says what is on its way (asks), and when it is there."""
    try:
        writer.direct(id, body.what, body.model, body.scene, body.wish)
    except Refused as e:
        raise HTTPException(422, str(e)) from None
    return _shown(id)


@router.delete("/movies/{id}/direct", dependencies=[may.adds])
def stop(id: int):
    if movies.row(id) is not None:
        writer.stop(id)
    return _shown(id)


@router.post("/movies/{id}/join", dependencies=[may.adds])
def join(id: int):
    """The movie joined again from the videos of its scenes: the joined video is no longer in the gallery."""
    try:
        movies.join_again(id)
    except Refused as e:
        raise HTTPException(422, str(e)) from None
    return _shown(id)


class People(BaseModel):
    said: str                       # people.ANSWERS


@router.post("/movies/{id}/people/{picture}", dependencies=[may.adds])
def who(id: int, picture: int, body: People):
    """Who is in a picture: nobody real, or people who agreed to it."""
    try:
        people.answer(picture, body.said)
    except Refused as e:
        raise HTTPException(422, str(e)) from None
    if m := movies.row(id):
        movies.changed(id, m["space"])
    return _shown(id)


@router.delete("/movies/{id}/review/{at}", dependencies=[may.adds])
def aside(id: int, at: int):
    """One of what was found when it was looked over, put aside; all of it with -1."""
    movies.put_aside(id, at)
    return _shown(id)


@router.get("/movies/{id}/versions")
def versions(id: int):
    """The script as it was before each change, the newest first."""
    return movies.versions(id) if movies.row(id) is not None else []


class Back(BaseModel):
    version: int | None = None      # none: the last change undone


@router.post("/movies/{id}/back", dependencies=[may.adds])
def back(id: int, body: Back):
    """The script as it was."""
    try:
        writer.stop(id)
        movies.go_back(id, body.version)
    except Refused as e:
        raise HTTPException(422, str(e)) from None
    return _shown(id)


@router.get("/choices")
def choices():
    """What there is to choose from: types of movie, looks, video models, and what a shot can be."""
    guide = lambda t: [{"id": g.id, "label": g.label, "group": g.group, "words": g.values["words"]} for g in words.of(t, {}).values()]  # noqa: E731
    term = lambda t: {"id": t.id, "label": t.label, "tip": t.tip}  # noqa: E731
    return {"rules": sense.rules({}), "kinds": guide(words.KINDS), "styles": guide(words.STYLES),
            "camera": {k: [term(t) for t in terms] for k, terms in camera.FIELDS.items()},
            "makers": [{"id": m.id, "label": m.label, "tip": m.tip, "least": m.least, "best": m.best, "most": m.most, "shots": m.shots, "speaks": m.speaks, "official": m.id == "h3",
                        "ways": [{"path": w.path, "label": w.label, "refs": w.refs, "words": w.words, "still": w.still} for w in m.ways]} for m in makers.makers().values()]}


@router.get("/templates")
def scene_templates():
    """The templates a scene can be made with, by what it starts from."""
    return templates.for_scenes()


class Defaults(BaseModel):
    """What new movies start with: the settings of a movie."""
    look: str = Field("", max_length=4000)
    language: str = "en"
    path: str = ""
    settings: dict[str, Any] = {}
    music: bool = False
    keep: bool = False
    longest: float = script.MAX
    official: bool = True
    brief: Brief = Brief()


def _defaults() -> dict:
    d = movies.defaults()
    return {**d, "brief": {**Brief().model_dump(), **d["brief"]}, "own": d != movies.FIRST}


@router.get("/defaults")
def defaults():
    return _defaults()


@router.put("/defaults", dependencies=[may.adds])
def set_defaults(body: Defaults):
    movies.set_defaults(body.model_dump())
    return _defaults()


@router.delete("/defaults", dependencies=[may.adds])
def no_defaults():
    movies.set_defaults(None)
    return _defaults()


@router.get("/movies/{id}/asked")
def asked(id: int):
    """What was asked of a language model for this movie, the newest first."""
    return writer.said_so_far(id)


@router.get("/movies/{id}/asked/{ask}")
def asked_one(id: int, ask: int):
    got = writer.said(id, ask)
    if got is None:
        raise HTTPException(404, "That is no longer kept.")
    return got


@router.post("/movies/{id}/asking")
def asking(id: int, body: Direct):
    """What would be asked, without asking it."""
    m = movies.row(id)
    if m is None:
        raise HTTPException(404, "That movie no longer exists.")
    every = writing.models()
    try:
        first = writer.asked_for(m, body.what, next((x for x in every if x["file"] == body.model), every[0]), body.scene, body.wish)[0]
    except Refused as e:
        raise HTTPException(422, str(e)) from None
    return {"instructions": first["instructions"], "text": first["text"]}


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
    """The movie each video of the gallery is, or was made for (of), and those that stand for a movie that is not finished
    (open): a click on one goes to the movie."""
    c = database()
    takes = {r["job"]: r["movie"] for r in c.execute("SELECT t.job, t.movie FROM x_movie_takes t JOIN x_movies m ON m.id = t.movie WHERE m.space = ?", (spaces.current(),))}
    of = {f["id"]: takes[job] for job, f in library.made_by(takes).items() if "artifact" not in f.keys()}
    unfinished = {id for id in set(of.values()) if not movies.finished(movies.row(id))}
    going = [v for v, id in of.items() if id in unfinished]
    of.update({r["video"]: r["id"] for r in c.execute("SELECT id, video FROM x_movies WHERE space = ? AND video IS NOT NULL", (spaces.current(),))})
    return {"of": of, "open": going}
