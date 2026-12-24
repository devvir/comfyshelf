"""An Inspect job ended: what its checkers found is kept and shown on the image (app/inspection/jobs.py)."""
from __future__ import annotations

from .. import db, events, failed
from ..states import JOB


@events.on("job.ended")
def found(e: events.Event) -> None:
    from .. import jobqueue
    from ..inspection import jobs
    c = db.connect()
    if not c.execute("SELECT 1 FROM inspect_jobs WHERE prompt_id = ?", (e.data["id"],)).fetchone():
        return
    state = e.data.get("state")
    if state not in (JOB.DONE, JOB.FAILED):  # cancelled: nothing was asked of it any more
        c.execute("DELETE FROM inspect_jobs WHERE prompt_id = ?", (e.data["id"],))
        c.commit()
        return
    # failed part of the way (the engine stopped, the card ran out of memory): what its checkers had found by then is
    # kept, not thrown away with the job. While the failed job is kept (Failed jobs: Queue again), what it is for
    # stays known, so the answers of that run are read too; a job that is not kept is asked for again from Inspect
    try:
        outputs = jobqueue.outputs_of(c, e.data["id"])
    except Exception:  # noqa: BLE001 - nothing readable was made
        outputs = {}
    kept = state == JOB.FAILED and c.execute(f"SELECT 1 FROM queue WHERE id = ? AND {failed.KEPT}", (e.data["id"],)).fetchone() is not None
    ids = jobs.finished(c, e.data["id"], outputs or {}, keep=kept)
    c.commit()
    if ids:
        events.emit("image.changed", e.profile, ids=ids, what="flaws")

