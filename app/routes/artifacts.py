"""Artifacts (app/artifacts.py): an image's, in order, and each one's file and thumbnail. An artifact is seen by
whoever can see its image: the space it was made in."""
from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from .. import artifacts, db, may, media, users
from .. import schemas as S

router = APIRouter(dependencies=[may.anyone])


def _url(aid: int, sha: str | None, kind: str) -> str:
    return f"/api/artifacts/{aid}/{kind}?v={(sha or '')[:12]}"


def _ahead(c, job: str) -> list[dict]:
    """What a job not done yet is made from (artifacts.ahead), as its result's artifacts will show it."""
    out = []
    for n, (what, r, label) in enumerate(artifacts.ahead(c, job), 1):
        mine = what == "image"
        out.append({"id": -r["id"] if mine else r["id"], "image": r["id"] if mine else None, "given": True, "kind": "input" if mine else r["kind"], "label": label, "ord": n,
                    "file": db.media_url("file", r["id"], r["sha256"]) if mine else _url(r["id"], r["sha256"], "file"),
                    "thumb": db.media_url("thumb", r["id"], r["sha256"]) if mine else _url(r["id"], r["sha256"], "thumb"),
                    "width": r["width"], "height": r["height"], "video": media.is_video(r["path"]), "sha256": r["sha256"]})
    for a in out:
        a["image"] = a["image"] if a["image"] is not None else artifacts.in_gallery(c, a["sha256"], users.profile_id())
    return out


@router.get("/api/queue/{job}/artifacts", response_model=list[S.Artifact])
def of_job(job: str):
    """What a job is made from, before its result is here (and for a job that ended without one)."""
    c = db.connect()
    if not c.execute("SELECT 1 FROM queue WHERE id = ? AND profile = ?", (job, users.profile_id())).fetchone():
        return []
    return _ahead(c, job)


@router.get("/api/images/{iid}/artifacts", response_model=list[S.Artifact])
def of_image(iid: int):
    """The image's artifacts, in the order they were made (none: it has none, or it is not in this space)."""
    c = db.connect()
    if not c.execute("SELECT 1 FROM images WHERE id = ? AND profile = ?", (iid, users.profile_id())).fetchone():
        return []
    return [{"id": r["id"], "kind": r["kind"], "label": r["label"], "ord": r["ord"], "file": _url(r["id"], r["sha256"], "file"),
             "thumb": "" if artifacts.is_sound(r["path"]) else _url(r["id"], r["sha256"], "thumb"), "width": r["width"], "height": r["height"],
             "video": media.is_video(r["path"]), "sound": artifacts.is_sound(r["path"]),
             "sha256": r["sha256"], "image": None if artifacts.is_sound(r["path"]) else artifacts.in_gallery(c, r["sha256"], users.profile_id())}
            for r in artifacts.of_image(c, iid)]


@router.get("/api/artifacts/{aid}", response_model=S.ArtifactDetail)
def details(aid: int):
    """One artifact: its file's hash and size, and the model, settings and prompt it was made with, where it says."""
    import json

    from .. import arrival, comfymeta, facts, hashes, live, shelf
    c, path = db.connect(), _path(aid)
    r = c.execute("SELECT * FROM artifacts WHERE id = ?", (aid,)).fetchone()
    made = None
    try:
        graph = json.loads(r["graph_json"] or arrival.parse_file(path)[1] or "null")
        if graph:
            m = comfymeta.parse_graph(graph)
            made = {**live.summary(c, graph), "facts": facts.of(graph), "positive": m["positive"], "negative": m["negative"], "denoise": m["denoise"], "family_label": shelf.families.label(m["family"])}
    except (comfymeta.ParseError, ValueError, OSError):
        pass  # a photograph, or a workflow that makes nothing this reads
    sha = r["sha256"] or hashes.of_file(path)
    return {"file": _url(aid, sha, "file"), "thumb": _url(aid, sha, "thumb"), "label": r["label"], "sha256": sha, "size": path.stat().st_size, "width": r["width"],
            "height": r["height"], "video": media.is_video(path), "image": artifacts.in_gallery(c, sha, users.profile_id()), "made": made}


@router.post("/api/artifacts/{aid}/gallery", response_model=S.BackInGallery, dependencies=[may.adds])
def to_gallery(aid: int):
    """The artifact's file in the gallery too, as an image of its own (the one there already, if it is)."""
    from .. import context
    c = db.connect()
    _path(aid)
    try:
        return {"id": artifacts.to_gallery(c, context.settings, aid)}
    except ValueError as e:
        raise HTTPException(422, str(e)) from None


def _path(aid: int) -> Path:
    r = db.connect().execute("SELECT path FROM artifacts WHERE id = ? AND profile = ?", (aid, users.profile_id())).fetchone()
    if not r or not Path(r["path"]).is_file():
        raise HTTPException(404, "The artifact's file was not found.")
    return Path(r["path"])


_KEEP = {"Cache-Control": "max-age=31536000, immutable"}  # the URL names the content (v)


@router.get("/api/artifacts/{aid}/file")
def file(aid: int, v: str = ""):
    return FileResponse(_path(aid), headers=_KEEP if v else {})


@router.get("/api/artifacts/{aid}/thumb")
def thumb(aid: int, v: str = ""):
    p = _path(aid)
    try:
        return FileResponse(artifacts.thumb(p), media_type="image/webp", headers=_KEEP if v else {})
    except OSError:  # no thumbnail can be made of it: the file itself
        return FileResponse(p)


@router.post("/api/artifacts/{aid}/restore", response_model=S.BackInGallery, dependencies=[may.adds])
def restore(aid: int):
    """An earlier version (a kept original, a video before an extension) back in the gallery, where it was."""
    from .. import context
    c = db.connect()
    if not c.execute("SELECT 1 FROM artifacts WHERE id = ? AND profile = ?", (aid, users.profile_id())).fetchone():
        raise HTTPException(404, "That earlier version no longer exists.")
    try:
        return {"id": artifacts.restore(c, context.settings, aid)}
    except ValueError as e:
        raise HTTPException(422, str(e)) from None


class DeleteIn(BaseModel):
    ids: list[int]


@router.post("/api/artifacts/delete", response_model=S.ArtifactsDeleted, dependencies=[may.adds])
def delete(body: DeleteIn):
    """Artifacts deleted for good (an image's history, trimmed): their files go where nothing else uses them."""
    from .. import context, events
    c, profile = db.connect(), users.profile_id()
    jobs = artifacts.delete(c, context.settings, body.ids, profile)
    if jobs:
        events.emit("artifact.deleted", profile, jobs=jobs)
    return {"jobs": jobs}


@router.post("/api/images/{iid}/undo-extension", response_model=S.BackInGallery, dependencies=[may.adds])
def undo_extension(iid: int):
    """The extension undone: the video before it back in the gallery, this one in the trash."""
    from .. import context
    c = db.connect()
    if not c.execute("SELECT 1 FROM images WHERE id = ? AND profile = ?", (iid, users.profile_id())).fetchone():
        raise HTTPException(404, "That video no longer exists.")
    try:
        return {"id": artifacts.undo_extension(c, context.settings, iid)}
    except ValueError as e:
        raise HTTPException(422, str(e)) from None
