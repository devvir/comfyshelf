"""Your stars: a rating of an image, yours in your space (attribute_values: an image's own value of "stars"). An
image being generated is a row of the gallery already (placeholders.py) and is rated like any other. A job that
waits is rated under the name its row will have (jobvalues.py). Either way the rating is the image's when its file
arrives. What was rated is said once saved (image.changed), and
what follows a rating (automatic enhancement taking back a job: listeners/ratings.py) reacts to that."""
from __future__ import annotations

import sqlite3

from . import events, jobvalues
from .attributes import storage

ATTR = jobvalues.RATED


def _put(c: sqlite3.Connection, profile: int, shas: list[str], stars: int) -> None:
    if stars:
        storage.put(c, ATTR, profile, "image", shas, [stars])
    else:
        storage.drop_own(c, ATTR, profile, shas)


def rate(c: sqlite3.Connection, profile: int, ids: list[int], stars: int, jobs: dict[int, str] | None = None) -> int:
    """These images' stars in a space (0: none). ids: images of that space. jobs: waiting jobs rated from their
    cards, {card id: job} (waiting.py). How many were rated."""
    from . import placeholders
    jobs = jobs or {}
    if not ids and not jobs:
        return 0
    shas = [r[0] for r in c.execute(f"SELECT sha256 FROM images WHERE id IN ({','.join('?' * len(ids))})", ids)] if ids else []
    shas += [placeholders.sha_of(j) for j in jobs.values()]
    ids = [*ids, *jobs]
    _put(c, profile, shas, stars)
    c.commit()
    events.emit("image.changed", profile, ids=ids, what=ATTR)
    return len(shas)
