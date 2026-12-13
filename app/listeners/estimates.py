"""How long a finished job took is kept for the Queue's estimates (queue.learn)."""
from __future__ import annotations

import json

from .. import db, events
from ..states import JOB


@events.on("job.ended")
def learn(e: events.Event) -> None:
    if e.data.get("state") != JOB.DONE:
        return
    from .. import queue
    c = db.connect()
    from .. import engines
    r = c.execute("SELECT graph, started_at, finished_at, engine FROM queue WHERE id = ?", (e.data.get("id"),)).fetchone()
    if r and r["started_at"] and r["finished_at"]:
        queue.learn(c, e.data["id"], json.loads(r["graph"]), r["finished_at"] - r["started_at"], engines.kind(r["engine"]))
        c.commit()
