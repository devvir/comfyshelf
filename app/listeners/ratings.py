"""What follows a rating: stars below the minimum set for automatic enhancement take back an enhancement of that
image still waiting in the queue (auto.rated)."""
from __future__ import annotations

from .. import db, events, rating
from ..attributes import storage


@events.on("image.changed")
def rated(e: events.Event) -> None:
    ids = [int(i) for i in e.data.get("ids") or []]
    if e.data.get("what") != rating.ATTR or not ids or e.profile is None:
        return
    from .. import auto, context
    c = db.connect()
    by_stars: dict[int, list[int]] = {}
    for iid, sha in c.execute(f"SELECT id, sha256 FROM images WHERE id IN ({','.join('?' * len(ids))})", ids).fetchall():
        got = storage.image_values(c, rating.ATTR, e.profile, sha)
        if got:
            by_stars.setdefault(int(got[0]), []).append(iid)
    for stars, its in by_stars.items():
        auto.rated(c, its, stars, context.comfy_client)
