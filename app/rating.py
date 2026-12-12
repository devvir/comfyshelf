"""Your stars: a rating of an image, yours in your space (attribute_values: an image's own value of "stars"). An
image waiting in the queue or being generated can be rated already: the rating is its job's own until the image
arrives (jobvalues.py). What was rated is said once saved (image.changed), and what follows a rating (automatic
enhancement taking back a job: listeners/ratings.py) reacts to that."""
from __future__ import annotations

import sqlite3

from . import events, jobqueue, jobvalues
from .attributes import storage

ATTR = jobvalues.RATED


def _put(c: sqlite3.Connection, profile: int, shas: list[str], stars: int) -> None:
    if stars:
        storage.put(c, ATTR, profile, "image", shas, [stars])
    else:
        storage.drop_own(c, ATTR, profile, shas)


def rate(c: sqlite3.Connection, profile: int, ids: list[int], stars: int) -> int:
    """These images' stars in a space (0: none). ids: images of that space. How many were rated."""
    if not ids:
        return 0
    shas = [r[0] for r in c.execute(f"SELECT sha256 FROM images WHERE id IN ({','.join('?' * len(ids))})", ids)]
    _put(c, profile, shas, stars)
    c.commit()
    events.emit("image.changed", profile, ids=ids, what=ATTR)
    return len(shas)


def rate_jobs(c: sqlite3.Connection, job_ids: list[str], stars: int) -> None:
    """The stars of the images these jobs make (0: none): the image's when it has arrived, else the job's own, which
    its image has as it arrives. job_ids: jobs the caller may change."""
    arrived: dict[int, list[int]] = {}
    for pid in job_ids:
        row = c.execute("SELECT * FROM queue WHERE id = ?", (pid,)).fetchone()
        if row is None:
            continue
        iid = jobqueue.image_of(c, row)
        if iid is None:
            jobvalues.give(c, pid, row["profile"], {ATTR: stars or None})
        else:
            arrived.setdefault(row["profile"], []).append(iid)
    c.commit()
    for profile, ids in arrived.items():
        rate(c, profile, ids, stars)
