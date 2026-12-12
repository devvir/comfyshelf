"""Files follow their collection. When images or prompts are given a value of the attribute that files images (its
role: "folder"), the files move to where it says, at once: an image given its own, and every image that follows a
prompt given one. Whoever changes a value says so (image.changed); nothing that sets a collection moves files
itself. The move job (jobs.py) still puts right whatever was changed while the app was not running."""
from __future__ import annotations

from .. import attributes, db, events
from ..states import IMG


@events.on("image.changed")
def refile(e: events.Event) -> None:
    a = attributes.get(str(e.data.get("what") or ""))
    if a is None or a.role != "folder":
        return
    from .. import context, mover, prefs
    from ..attributes import storage
    c = db.connect()
    ids = {int(i) for i in e.data.get("ids") or []}
    prompts = [str(h) for h in e.data.get("prompts") or []]
    for i in range(0, len(prompts), 500):
        part = prompts[i:i + 500]
        space = "" if e.profile is None else f" AND profile = {int(e.profile)}"
        ids |= {r[0] for r in c.execute(f"""SELECT id FROM images WHERE prompt_hash IN ({','.join('?' * len(part))}){space}
                                            AND missing = {IMG.PRESENT} AND NOT {storage.own(a.id)}""", part)}
    if not ids:
        return
    asked = events.origin.set(e.origin)  # the move is part of what that page asked for: said as its own doing, so it
    try:                                 # keeps the cards it changed in place, as it does for the change itself
        mover.move(prefs.sorted_dir(context.settings), context.settings.move_dirs, 0, log=lambda *_: None, ids=sorted(ids))
    finally:
        events.origin.reset(asked)
