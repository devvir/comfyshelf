"""Artifacts (artifacts.py) follow their images: a result takes what it was made from as its artifacts, forked: the
files its job was given, the image an enhancement started from, the video an extension continued (which also stay
in the gallery, or leave it, as the Enhance settings say); an extension tried again from a video before gets the way
to it. An image deleted for good takes its job's artifacts with it, once no other image of
that job is left."""
from __future__ import annotations

import json

from .. import db, events


@events.on("image.arrived")
def original(e: events.Event) -> None:
    job = e.data.get("job")
    if not job:
        return
    from .. import artifacts, context, prefs
    keep = prefs.now().enhance.result
    c = db.connect()
    kept = False
    r = c.execute("SELECT source_id, source_artifact, kind FROM submissions WHERE prompt_id = ?", (job,)).fetchone()
    if r is not None and r["kind"] in ("enhance", "auto") and r["source_id"]:
        kept = artifacts.keep_original(c, context.settings, r["source_id"], job, stay=keep.original_in_gallery)
    elif r is not None and r["kind"] == "extend":
        if r["source_artifact"]:  # tried again from a video before: the way to it
            artifacts.copy_chain(c, r["source_artifact"], job)
            c.commit()
            kept = True
        elif r["source_id"]:
            kept = artifacts.keep_original(c, context.settings, r["source_id"], job, "extended", "Before extending", artifacts.EXTENDING,
                                           stay=keep.extended_in_gallery)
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


@events.on("image.gone")
def gone(e: events.Event) -> None:
    if e.data.get("how") != "deleted" or not e.data.get("jobs"):
        return
    from .. import artifacts
    c = db.connect()
    jobs = [j for j in dict.fromkeys(e.data["jobs"]) if not c.execute("SELECT 1 FROM images WHERE job = ? LIMIT 1", (j,)).fetchone()]
    if jobs:
        artifacts.forget(c, jobs)
