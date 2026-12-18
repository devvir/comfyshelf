"""The prompt helper (app/prompting): its styles and model, a rewrite asked for and read back, the prompt finally
used, and everything kept as a fine-tuning set. A rewrite is a job in the engine: asking only queues it."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException
from fastapi.responses import PlainTextResponse

from .. import comfy, context, db, may, prompting, users
from .. import schemas as S

router = APIRouter(dependencies=[may.anyone])


def _here() -> bool:
    try:
        return prompting.MODEL in context.comfy_client.combo("CLIPLoader", "clip_name")
    except comfy.ComfyError:
        return False


@router.get("/api/prompting", response_model=S.PromptHelper)
def helper():
    c = db.connect()
    learned = c.execute("SELECT COUNT(*) FROM prompt_rewrites WHERE profile = ? AND final IS NOT NULL", (users.profile_id(),)).fetchone()[0]
    return {"styles": [{"id": s.id, "label": s.label, "about": s.for_, "families": list(s.families)} for s in prompting.styles().values()],
            "model": {"name": prompting.MODEL, "here": _here(), "url": prompting.MODEL_URL, "folder": prompting.MODEL_FOLDER},
            "learned": learned}


@router.post("/api/prompting/rewrite", response_model=S.PromptRewrite, dependencies=[may.adds])
def rewrite(body: S.RewriteBody):
    """A rewrite queued at the front of the queue: read it back with GET (prompt.rewritten says when it is there)."""
    if not _here():
        raise HTTPException(422, f"The prompt helper needs the model {prompting.MODEL}. Download it from the prompt helper.")
    all_ = prompting.styles()
    style = all_.get(body.style or "") or prompting.style_for(body.family)
    return prompting.submit(db.connect(), users.profile_id(), body.text.strip(), style)


@router.post("/api/prompting/rewrites", response_model=list[S.PromptRewrite], dependencies=[may.adds])
def rewrites(body: S.RewritesBody):
    """Many rewrites, queued at the front in their order (Tools > Prompts). Read them back with GET."""
    if not _here():
        raise HTTPException(422, f"The prompt helper needs the model {prompting.MODEL}. Download it from the prompt helper.")
    texts = [t.strip() for t in body.texts if t.strip()][:200]
    style = prompting.styles().get(body.style or "") or prompting.style_for(body.family)
    return prompting.submit_many(db.connect(), users.profile_id(), texts, style)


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
