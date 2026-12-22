"""Videos whose length is not known yet (in the library before lengths were kept, or added by a way that did not read
it): read a batch at a time, so the gallery shows every video's length without reading files while it lists them."""
from .. import db, events, media, workers

BATCH = 200


def _run() -> None:
    c = db.connect()
    rows = c.execute("SELECT id, path, profile FROM images WHERE kind = 'videos' AND duration IS NULL AND missing = 0 LIMIT ?",
                     (BATCH,)).fetchall()
    for r in rows:
        c.execute("UPDATE images SET duration = ? WHERE id = ?", (media.duration(r["path"]) or -1.0, r["id"]))
    if rows:
        c.commit()
        for p in {r["profile"] for r in rows}:  # the cards shown read their lengths again
            events.emit("image.changed", p, ids=[r["id"] for r in rows if r["profile"] == p], what="duration")


worker = workers.Loop("durations", 30.0, _run)
