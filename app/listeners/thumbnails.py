"""An image arrived (its job finished, or its file was found): its thumbnail is asked for. The thumbnails' worker
makes it in the background (thumbs.py); this returns at once, so nothing that follows an arrival waits on it."""
from __future__ import annotations

from .. import events, thumbs


@events.on("image.arrived")
def wanted(e: events.Event) -> None:
    if e.data.get("id") is not None:
        thumbs.want(int(e.data["id"]))
