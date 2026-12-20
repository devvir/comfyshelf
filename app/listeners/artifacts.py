"""Artifacts (artifacts.py) follow their images: an enhanced image takes the image it started from as its original,
and an extended video the video it started from (when the Enhance settings say so); an extension tried again from a
video before gets the way to it. An image deleted for good takes its job's artifacts with it, once no other image of
that job is left."""
from __future__ import annotations

from .. import db, events


@events.on("image.arrived")
def original(e: events.Event) -> None:
    job = e.data.get("job")
    if not job:
        return
    from .. import artifacts, context, prefs
    keep = prefs.now().enhance.result
    c = db.connect()
    r = c.execute("SELECT source_id, source_artifact, kind FROM submissions WHERE prompt_id = ?", (job,)).fetchone()
    if r is None:
        return
    kept = False
    if r["kind"] in ("enhance", "auto") and r["source_id"] and keep.original_artifact:
        kept = artifacts.keep_original(c, context.settings, r["source_id"], job)
    elif r["kind"] == "extend" and keep.extended_artifact:
        if r["source_artifact"]:  # tried again from a video before: the way to it
            artifacts.copy_chain(c, r["source_artifact"], job)
            c.commit()
            kept = True
        elif r["source_id"]:
            kept = artifacts.keep_original(c, context.settings, r["source_id"], job, "extended", "Before extending", artifacts.EXTENDING)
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
