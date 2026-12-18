"""Artifacts (artifacts.py) follow their images: an enhanced image takes the image it started from as its original
(when the Enhance setting says so), and an image deleted for good takes its job's artifacts with it, once no other
image of that job is left."""
from __future__ import annotations

from .. import db, events


@events.on("image.arrived")
def original(e: events.Event) -> None:
    job = e.data.get("job")
    if not job:
        return
    from .. import artifacts, context, prefs
    if not prefs.now().enhance.result.original_artifact:
        return
    c = db.connect()
    r = c.execute(f"SELECT source_id FROM submissions WHERE prompt_id = ? AND source_id IS NOT NULL AND kind IN {artifacts.ENHANCING}", (job,)).fetchone()
    if r and artifacts.keep_original(c, context.settings, r[0], job):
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
