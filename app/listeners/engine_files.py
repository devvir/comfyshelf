"""The files a job's nodes made at the engine belong to the job's space (app/engine_files.py)."""
from __future__ import annotations

from .. import db, engine_files, events


@events.on("job.ended")
def made(e: events.Event) -> None:
    from .. import context  # the engine's monitor: there once the app has started
    run = context.monitor.run(e.data["id"]) if context.monitor else None
    if run and e.profile is not None:
        c = db.connect()
        engine_files.record_outputs(c, run["outputs"], e.profile)
        c.commit()
