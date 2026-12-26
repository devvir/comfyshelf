"""An image deleted for good takes with it what was kept about it: nothing of it stays behind. What is kept by
content (its thumbnail, its scores) goes once no image with that content is left anywhere; what a space gave
it (stars, tags, a collection of its own) goes once that space has no such image; what was noted about this
one image (automatic enhancement, where it was moved from) goes with it."""
from __future__ import annotations

from .. import db, events


@events.on("image.gone")
def purge(e: events.Event) -> None:
    if e.data.get("how") != "deleted":
        return
    from .. import context, thumbs
    c = db.connect()
    ids, shas = [int(i) for i in e.data.get("ids") or []], [str(s) for s in e.data.get("shas") or []]
    for i in range(0, len(ids), 900):
        chunk = ids[i:i + 900]
        q = ",".join("?" * len(chunk))
        c.execute(f"DELETE FROM auto WHERE image_id IN ({q})", chunk)
        c.execute(f"DELETE FROM moves WHERE image_id IN ({q})", chunk)
        c.execute(f"UPDATE submissions SET source_id = NULL WHERE source_id IN ({q})", chunk)
    for sha in shas:
        if e.profile is not None and not c.execute("SELECT 1 FROM images WHERE sha256 = ? AND profile = ? LIMIT 1", (sha, e.profile)).fetchone():
            if not c.execute("SELECT 1 FROM artifacts WHERE sha256 = ? AND profile = ? AND kind = 'part' LIMIT 1", (sha, e.profile)).fetchone():  # (a part of a result has it again when it goes back)
                c.execute("DELETE FROM attribute_values WHERE profile = ? AND kind = 'image' AND target = ?", (e.profile, sha))
            c.execute("DELETE FROM engine_files WHERE profile = ? AND type = 'input' AND name LIKE ?", (e.profile, f"shelf-{sha[:16]}.%"))
        if not c.execute("SELECT 1 FROM images WHERE sha256 = ? LIMIT 1", (sha,)).fetchone():
            c.execute("DELETE FROM scores WHERE sha256 = ?", (sha,))
            for size in (thumbs.SIZE, thumbs.PREVIEW):
                thumbs.path_of(context.settings.thumb_dir, sha, size).unlink(missing_ok=True)
    c.commit()
