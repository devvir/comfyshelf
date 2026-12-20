"""A job that ended well: its images indexed and filed now, not at the staging folder's next look (jobs.py, every
second). Whether or not a page is open: nothing waits for a page to ask."""
from __future__ import annotations

from .. import events


@events.on("job.ended")
def look_now(e: events.Event) -> None:
    if e.data.get("state") != "done":
        return
    from .. import context, jobs
    if not jobs.state["running"]:
        jobs.start(jobs.after_scan(), context.settings, auto=True)
