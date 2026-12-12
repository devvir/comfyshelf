"""Predicted stars reach the open pages: scores are written by the scorer's own process (app/scores.py), which
cannot tell the pages itself. This looks every few seconds for scores written since it last looked, and says which
images changed, in each image's space, as any other change to an image is said (image.changed, what: stars)."""
from .. import db, events, prefs
from ..workers import Loop
from ..states import IMG

_since = {"at": None}


def _tell() -> None:
    if not prefs.now().gallery.scores.on:
        return
    c = db.connect()
    if _since["at"] is None:  # from now on: what was scored before the server started, the pages read already
        _since["at"] = c.execute("SELECT coalesce(max(at), 0) FROM scores").fetchone()[0]
        return
    top = c.execute("SELECT max(at) FROM scores WHERE at > ?", (_since["at"],)).fetchone()[0]
    if top is None:
        return
    per: dict[int, list[int]] = {}
    for r in c.execute(f"""SELECT i.id, i.profile FROM images i JOIN scores s ON s.sha256 = i.sha256
                          WHERE s.at > ? AND s.at <= ? AND i.missing = {IMG.PRESENT}""", (_since["at"], top)):
        per.setdefault(r["profile"], []).append(r["id"])
    _since["at"] = top
    for profile, ids in per.items():
        events.emit("image.changed", profile, ids=ids, what="stars")


worker = Loop("scored", 3, _tell)
