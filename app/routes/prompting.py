"""The prompt helper (app/prompting): its styles and model, a rewrite asked for and read back, the prompt finally
used, and everything kept as a fine-tuning set. A rewrite is a job in the engine: asking only queues it."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException
from fastapi.responses import PlainTextResponse

from .. import comfy, context, db, may, media, prompting, users
from ..prompting import servers
from .. import schemas as S

router = APIRouter(dependencies=[may.anyone])


def _here() -> bool:
    try:
        return prompting.MODEL in context.comfy_client.combo("CLIPLoader", "clip_name")
    except comfy.ComfyError:
        return False


def _encoders() -> list[str]:
    try:
        return context.comfy_client.combo("CLIPLoader", "clip_name")
    except comfy.ComfyError:
        return []


def _vision() -> dict:
    """The language model that describes a picture: the first the engine has, else the first to download."""
    found = prompting.vision_model(_encoders())
    name, _kind, url = found or prompting.VISION[0]
    return {"name": name, "here": found is not None, "url": url, "folder": prompting.MODEL_FOLDER}


@router.get("/api/prompting", response_model=S.PromptHelper)
def helper():
    c = db.connect()
    learned = c.execute("SELECT COUNT(*) FROM prompt_rewrites WHERE profile = ? AND final IS NOT NULL", (users.profile_id(),)).fetchone()[0]
    return {"styles": [{"id": s.id, "label": s.label, "about": s.for_, "families": list(s.families)} for s in prompting.styles().values()],
            "model": {"name": prompting.MODEL, "here": _here(), "url": prompting.MODEL_URL, "folder": prompting.MODEL_FOLDER},
            "writers": [{"file": m["file"], "label": m["label"], "cloud": bool(m.get("cloud"))} for m in servers.models()],
            "vision": _vision(), "learned": learned}


@router.post("/api/prompting/describe", response_model=S.PromptRewrite, dependencies=[may.adds])
def describe(body: S.DescribeBody):
    """A description of an image's picture queued at the front of the queue: read it back as a rewrite (GET)."""
    from pathlib import Path

    from ..inpaint import upload_name
    found = prompting.vision_model(_encoders())
    if not found:
        name = prompting.VISION[0][0]
        raise HTTPException(422, f"Describing a picture needs a language model that can see, such as {name}. Download it from the prompt helper.")
    from .images import own_ids
    c = db.connect()
    row = c.execute("SELECT id, path, sha256 FROM images WHERE id = ?", (body.image_id,)).fetchone() if own_ids(c, [body.image_id]) else None
    if not row or not row["path"] or not Path(row["path"]).is_file():
        raise HTTPException(404, "That file is no longer in the library.")
    if media.is_video(Path(row["path"])):
        raise HTTPException(422, "Only a picture can be described, not a video.")
    picture = (row["path"], upload_name(row["sha256"], Path(row["path"])))
    return prompting.submit_description(c, users.profile_id(), picture, found[:2], "videos" if body.video else "images", f"#{row['id']}")


@router.post("/api/prompting/rewrite", response_model=S.PromptRewrite, dependencies=[may.adds])
def rewrite(body: S.RewriteBody):
    """A rewrite queued at the front of the queue, or asked of the writer the person chose (a language model server,
    a cloud service): read it back with GET (prompt.rewritten says when it is there)."""
    by = {}
    if body.writer:  # only one that is offered now: a name alone never sends a text anywhere
        if body.writer not in {m["file"] for m in servers.models()}:
            raise HTTPException(422, "That language model is no longer offered. Choose another.")
        by = {"model": (body.writer, servers.TYPE)}
    elif not _here():
        raise HTTPException(422, f"The prompt helper needs the model {prompting.MODEL}. Download it from the prompt helper.")
    if body.parts:  # a story split into numbered parts, for a video made a part at a time
        return prompting.submit(db.connect(), users.profile_id(), body.text.strip(), prompting.split_style(body.parts),
                                max_tokens=min(4096, 150 + 90 * body.parts), **by)
    all_ = prompting.styles()
    style = all_.get(body.style or "") or prompting.style_for(body.family)
    return prompting.submit(db.connect(), users.profile_id(), body.text.strip(), style, **by)


@router.post("/api/prompting/rewrite/{rid}/stop", response_model=S.Ok, dependencies=[may.adds])
def stop(rid: int):
    """One a server or a cloud service is writing, stopped (one the engine writes is a job: cancelled in the queue)."""
    if prompting.get(db.connect(), users.profile_id(), rid) is None:
        raise HTTPException(404, "There is no such rewrite.")
    servers.stop(rid)
    return {"ok": True}


@router.post("/api/prompting/rewrites", response_model=list[S.PromptRewrite], dependencies=[may.adds])
def rewrites(body: S.RewritesBody):
    """Many rewrites, queued at the front in their order (Library > Prompts). Read them back with GET."""
    if not _here():
        raise HTTPException(422, f"The prompt helper needs the model {prompting.MODEL}. Download it from the prompt helper.")
    texts = [t.strip() for t in body.texts if t.strip()][:200]
    style = prompting.styles().get(body.style or "") or prompting.style_for(body.family)
    return prompting.submit_many(db.connect(), users.profile_id(), texts, style)


@router.get("/api/prompting/written/{rid}", response_model=S.PromptWritten)
def written(rid: int):
    """What the language model has written of one until now. What it writes on is said as it comes (prompt.progress)."""
    from ..prompting import peek
    return peek.so_far(rid, users.profile_id())


@router.get("/api/prompting/rewrites", response_model=list[S.PromptRewrite])
def read_many(ids: str):
    """These rewrites (ids: comma-separated), as they are now."""
    c, profile = db.connect(), users.profile_id()
    return [r for i in ids.split(",")[:200] if i.strip().isdigit() and (r := prompting.get(c, profile, int(i)))]


@router.get("/api/prompting/rewrite/{rid}", response_model=S.PromptRewrite)
def read(rid: int):
    got = prompting.get(db.connect(), users.profile_id(), rid)
    if not got:
        raise HTTPException(404, "That rewrite no longer exists.")
    return got


@router.post("/api/prompting/rewrite/{rid}/use", response_model=S.PromptRewrite, dependencies=[may.adds])
def use(rid: int, body: S.UseBody):
    """The prompt finally used for the rewrite: as written, or corrected. The next rewrites learn from it."""
    got = prompting.use(db.connect(), users.profile_id(), rid, body.final)
    if not got:
        raise HTTPException(404, "That rewrite no longer exists.")
    return got


@router.get("/api/prompting/export", response_class=PlainTextResponse)
def export():
    """Every rewrite kept, as a fine-tuning set (JSON lines, one chat each)."""
    return PlainTextResponse(prompting.export(db.connect(), users.profile_id()), media_type="application/jsonl",
                             headers={"Content-Disposition": 'attachment; filename="prompt-rewrites.jsonl"'})
