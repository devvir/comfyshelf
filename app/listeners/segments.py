"""A long video worked on in pieces (segments.py): each piece kept aside as it arrives, the pieces joined when the last
one is there, and all of them ended when one fails or is cancelled."""
from __future__ import annotations

from .. import db, events


@events.on("owned.changed")
def piece(e: events.Event) -> None:
    from .. import segments
    if e.data.get("owner") == segments.OWNER and e.data.get("job") and e.data.get("id"):
        segments.arrived(db.connect(), e.data["job"], e.data["id"])


@events.on("job.ended")
def over(e: events.Event) -> None:
    from .. import context, jobqueue, segments
    c = db.connect()
    rest = segments.ended(c, e.data.get("id") or "", e.data.get("state") or "")
    if rest:
        jobqueue.cancel(c, context.comfy_client, rest, wait=False)
