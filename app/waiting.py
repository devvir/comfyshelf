"""The jobs waiting in the queue, read as the images they will be.

A waiting job is a row of the queue and nothing else. When something asks about waiting jobs as images (the gallery
with "Queued" on, the Attributes window opened on jobs, a rating given to one), they are read here: each job's
workflow says what its image will have, and those values are put in a table in memory with the columns of the images
table. The gallery's own filters, order and cards then work on that table as they do on images. Nothing is written
to the library, and nothing is read until it is asked for.

A waiting job's card has a negative id (ID): no image has one, and it is the same for as long as the job waits. A
job that starts gets a row of the images table (placeholders.py) with an id of its own.

What a job's workflow says is worked out once for each job and kept while this server runs (a job's workflow does
not change). The table belongs to one database connection and is filled again only when the waiting jobs are not the
ones it holds."""
from __future__ import annotations

import sqlite3
import threading

from . import placeholders
from .states import JOB

TABLE = "temp.waiting"
ID = "-q.rowid"  # a waiting job's id as a card, from its row of the queue

_read: dict[str, dict] = {}      # job id -> its image's columns
_held = threading.local()        # .jobs: what this thread's connection has in its table


def table(c: sqlite3.Connection) -> str:
    """The table of the waiting jobs, as they are now. Its name, to read FROM."""
    ids = [r[0] for r in c.execute(f"SELECT id FROM queue WHERE state = '{JOB.WAITING}' ORDER BY rowid")]
    now = (id(c), tuple(ids))
    if getattr(_held, "jobs", None) == now:
        return TABLE
    c.execute(f"CREATE TEMP TABLE IF NOT EXISTS waiting AS SELECT * FROM main.images WHERE 0")
    c.execute("CREATE INDEX IF NOT EXISTS temp.waiting_id ON waiting(id)")
    c.execute("CREATE INDEX IF NOT EXISTS temp.waiting_sha ON waiting(sha256)")
    c.execute("CREATE INDEX IF NOT EXISTS temp.waiting_prompt ON waiting(prompt_hash)")
    new = [i for i in ids if i not in _read]
    for at in range(0, len(new), 500):
        part = new[at:at + 500]
        for row in c.execute(f"SELECT q.rowid AS card, q.*, {placeholders.SIG} FROM queue q WHERE q.id IN ({','.join('?' * len(part))})", part).fetchall():
            _read[row["id"]] = {**placeholders.values(row)[0], "id": -row["card"]}
    if len(_read) > len(ids) + 2000:  # jobs that left the queue: forgotten now and then
        waiting = set(ids)
        for k in [k for k in _read if k not in waiting]:
            _read.pop(k, None)
    rows = [_read[i] for i in ids if i in _read]
    c.execute(f"DELETE FROM {TABLE}")
    if rows:
        cols = list(rows[0])
        c.executemany(f"INSERT INTO {TABLE}({','.join(cols)}) VALUES ({','.join('?' * len(cols))})", [tuple(r[k] for k in cols) for r in rows])
    c.commit()  # (only this connection's table in memory was written)
    _held.jobs = now
    return TABLE


def source(c: sqlite3.Connection) -> str:
    """FROM this, a query written over images reads the waiting jobs."""
    return f"{table(c)} AS images"


def where(f) -> tuple[str, list]:
    """A filter's conditions (Filter.where), written over the waiting jobs: where a condition looks up images by
    their values, it looks up the jobs."""
    from .attributes import storage
    told = storage.SOURCE.set(TABLE)
    try:
        return f.where()
    finally:
        storage.SOURCE.reset(told)


def card_id(c: sqlite3.Connection, job: str) -> int | None:
    """A waiting job's id as a card (None: it does not wait)."""
    r = c.execute(f"SELECT {ID} FROM queue q WHERE q.id = ? AND q.state = '{JOB.WAITING}'", (job,)).fetchone()
    return r[0] if r else None


def jobs_of(c: sqlite3.Connection, ids: list[int], profile: int) -> dict[int, str]:
    """Of these card ids, the waiting jobs of a space: {card id: job id}. An image's id is not among them."""
    mine = [-i for i in ids if i < 0]
    out = {}
    for at in range(0, len(mine), 500):
        part = mine[at:at + 500]
        out |= {-r[0]: r[1] for r in c.execute(f"""SELECT rowid, id FROM queue WHERE state = '{JOB.WAITING}' AND profile = ?
                                                   AND rowid IN ({','.join('?' * len(part))})""", [profile, *part])}
    return out


def has_prompt(c: sqlite3.Connection, profile: int, prompt_hash: str) -> bool:
    """A job of this prompt waits in a space."""
    return c.execute(f"SELECT 1 FROM {table(c)} WHERE profile = ? AND prompt_hash = ? LIMIT 1", (profile, prompt_hash)).fetchone() is not None


def shown(f) -> bool:
    """The gallery was asked for the waiting jobs too ("Queued" on, and not the trash or the missing files)."""
    return f.extra.get("queued", "") == "1" and f.extra.get("meta", "") != "trash" and not f.missing


def key_cols(keys: list) -> str:
    """The order's values (Filter.keys) as columns k0_, k1_... of a query, to place jobs among images (among)."""
    return "".join(f", {k} AS k{i}_" for i, (k, _d, _last) in enumerate(keys))


def _before(a, b, keys: list) -> bool:
    """Row a comes before row b in the gallery's order (as SQLite sorts: no value first when rising, last when
    falling, or last either way where the order says so)."""
    for i, (_k, desc, last) in enumerate(keys):
        x, y = a[f"k{i}_"], b[f"k{i}_"]
        if x == y:
            continue
        if x is None or y is None:
            return (y is None) if (last or desc) else (x is None)
        return x > y if desc else x < y
    return False


def among(images: list, jobs: list, keys: list) -> list:
    """Images and jobs as one list in the gallery's order. Both come in that order already."""
    out, j = [], 0
    for im in images:
        while j < len(jobs) and _before(jobs[j], im, keys):
            out.append(jobs[j])
            j += 1
        out.append(im)
    return out + jobs[j:]


def is_job(r) -> bool:
    return r["id"] < 0
