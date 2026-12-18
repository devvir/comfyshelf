"""A prompt helper's job ended: what the language model wrote is kept, and the page told (app/prompting)."""
from __future__ import annotations

from .. import db, events


@events.on("job.ended")
def rewritten(e: events.Event) -> None:
    c = db.connect()
    if not c.execute("SELECT 1 FROM prompt_rewrites WHERE job = ?", (e.data["id"],)).fetchone():
        return
    from .. import comfy, context, prompting
    outputs = {}
    if e.data.get("state") == "done":
        try:
            outputs = (context.comfy_client.history(e.data["id"]) or {}).get("outputs") or {}
        except comfy.ComfyError:
            pass
        if not outputs and context.monitor:
            outputs = (context.monitor.run(e.data["id"]) or {}).get("outputs") or {}
    rid = prompting.finished(c, e.data["id"], e.data.get("state") or "", outputs, e.data.get("error"))
    if rid is not None:
        events.emit("prompt.rewritten", e.profile, id=rid)
