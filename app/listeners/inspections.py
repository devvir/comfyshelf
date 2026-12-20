"""An Inspect job ended: what its checkers found is kept and shown on the image (app/inspection/jobs.py)."""
from __future__ import annotations

from .. import db, events
from ..states import JOB


@events.on("job.ended")
def found(e: events.Event) -> None:
    if e.data.get("state") != JOB.DONE:
        c = db.connect()
        c.execute("DELETE FROM inspect_jobs WHERE prompt_id = ?", (e.data["id"],))
        c.commit()
        return
    from .. import jobqueue
    from ..inspection import jobs
    c = db.connect()
    if not c.execute("SELECT 1 FROM inspect_jobs WHERE prompt_id = ?", (e.data["id"],)).fetchone():
        return
    outputs = jobqueue.outputs_of(c, e.data["id"])
    ids = jobs.finished(c, e.data["id"], outputs)
    c.commit()
    if ids:
        events.emit("image.changed", e.profile, ids=ids, what="flaws")
