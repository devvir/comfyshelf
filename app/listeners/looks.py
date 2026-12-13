"""An image arrived: what the measures of likeness keep of it is worked out now, in the background (looks.work)."""
from __future__ import annotations

from .. import events, looks


@events.on("image.arrived")
def arrived(e: events.Event) -> None:
    looks.wake()
