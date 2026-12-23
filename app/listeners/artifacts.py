"""Artifacts (artifacts.py) follow their images: a result takes what it was made from as its artifacts, forked: the
files its job was given, the file an enhancement or a template started from, the video an extension continued (which
also stay in the gallery, or leave it, as chosen where it was asked for: submissions.keep_source); an extension tried
again from a video before gets the way to it. An image deleted for good takes its job's artifacts with it, once no other image of
that job is left."""
from __future__ import annotations

import json

from .. import db, events


@events.on("image.arrived")
def original(e: events.Event) -> None:
    job = e.data.get("job")
    if not job:
        return
    from .. import artifacts, context
    c = db.connect()
    kept = False
    r = c.execute("SELECT source_id, source_artifact, kind, keep_source, what FROM submissions WHERE prompt_id = ?", (job,)).fetchone()
    if r is not None and r["source_id"] and e.data.get("id") and r["kind"] in ("enhance", "auto", "apply", "extend"):
        # first, before the image it was made from leaves the gallery: the side panel on that one moves to this one
        events.emit("image.followed", e.profile, was=r["source_id"], now=e.data["id"])
    stay = bool(r and r["keep_source"])  # the choice made where it was asked for: the original stays in the gallery too
    if r is not None and r["kind"] in ("enhance", "auto", "apply") and r["source_id"]:
        label = f"Before {r['what'][0].lower()}{r['what'][1:]}" if r["what"] else "Original"  # what it was used for: Before face
        kept = artifacts.keep_original(c, context.settings, r["source_id"], job, "original", label,
                                       siblings=artifacts.ENHANCING if r["kind"] != "apply" else "('apply')", stay=stay)
    elif r is not None and r["kind"] == "extend":
        if r["source_artifact"]:  # tried again from a video before: the way to it
            artifacts.copy_chain(c, r["source_artifact"], job)
            c.commit()
            kept = True
            if r["source_id"] and not stay:  # the try made again, unless chosen to stay: to the trash (it can come back)
                _trash_try(c, r["source_id"])
        elif r["source_id"]:
            kept = artifacts.keep_original(c, context.settings, r["source_id"], job, "extended", "Before extending", artifacts.EXTENDING, stay=stay)
    # the files the job was given (the picture a video starts from): what it was made from
    q = c.execute("SELECT inputs FROM queue WHERE id = ?", (job,)).fetchone()
    try:
        given = json.loads(q["inputs"]) if q and q["inputs"] else []
    except ValueError:
        given = []
    for path, _name in given:
        kept = artifacts.keep_input(c, context.settings, job, path, e.profile) or kept
    if kept:
        events.emit("artifact.kept", e.profile, jobs=[job])


def _trash_try(c, iid: int) -> None:
    from .. import context, trash
    from ..states import IMG
    t = c.execute(f"SELECT id, sha256, profile FROM images WHERE id = ? AND missing = {IMG.PRESENT}", (iid,)).fetchone()
    if t:
        trash.delete(c, context.settings, t["profile"], [(t["id"], t["sha256"])])


@events.on("image.gone")
def gone(e: events.Event) -> None:
    if e.data.get("how") != "deleted" or not e.data.get("jobs"):
        return
    from .. import artifacts
    c = db.connect()
    jobs = [j for j in dict.fromkeys(e.data["jobs"]) if not c.execute("SELECT 1 FROM images WHERE job = ? LIMIT 1", (j,)).fetchone()]
    if jobs:
        artifacts.forget(c, jobs)
