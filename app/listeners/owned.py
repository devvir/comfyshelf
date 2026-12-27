"""A picture a job made for an extension is the extension's own as it arrives (owned.arrived): it never stays in the gallery."""
from __future__ import annotations

from .. import db, events


@events.on("image.arrived")
def arrived(e: events.Event) -> None:
    from .. import context, owned
    c = db.connect()
    r = c.execute("SELECT job, profile FROM images WHERE id = ?", (e.data.get("id"),)).fetchone()  # (its row says its job: the file's name does not always)
    if r is not None and r["job"]:
        owned.arrived(c, context.settings, r["profile"], e.data["id"], r["job"])
