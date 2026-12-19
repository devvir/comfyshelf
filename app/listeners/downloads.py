"""A model download that ended well: what the engines said about their model lists is not given again, so the
next look (Workflows, Enhance, the canvas, New task) sees the new file at once, not a minute later."""
from __future__ import annotations

from .. import events


@events.on("download.ended")
def fresh_lists(e: events.Event) -> None:
    if e.data.get("state") != "done":
        return
    from .. import context, engines
    for eng in (engines.machine.all if engines.machine else []):
        eng.client.drop()
    context.comfy_client.drop()
