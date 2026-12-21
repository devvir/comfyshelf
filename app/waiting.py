"""The jobs waiting in the queue, read as the images they will be.

A waiting job is a row of the queue and nothing else. When something asks about waiting jobs as images (the gallery
with "Queued" on, the Attributes window opened on jobs, a rating given to one), they are read here: what each job's
image will have, kept when the job was first read (queue.describe, job_info.as_image), is read by the database as the
columns of the images table, through a view. The gallery's own filters, order and cards then work on it as they do
on images. Nothing is copied: a hundred thousand waiting jobs take no memory until a query reads them.

A waiting job's card has a negative id (ID): no image has one, and it is the same for as long as the job waits. A
job that starts gets a row of the images table (placeholders.py) with an id of its own. A job is among them once it
has been read: the first in line when the view is asked for, the rest by the background (background/describe.py)."""
from __future__ import annotations

import sqlite3
import threading

from . import placeholders
from .states import JOB

TABLE = "temp.waiting"
ID = "-q.rowid"  # a waiting job's id as a card, from its row of the queue

_made = threading.local()  # .conn: the connection whose view is made (each connection has its own temp schema)


def table(c: sqlite3.Connection) -> str:
    """The waiting jobs as images: a view over the queue and what was kept of each job. Its name, to read FROM."""
    from . import queue
    if getattr(_made, "conn", None) is not c:
        cols = [r[1] for r in c.execute("PRAGMA main.table_info(images)")]
        vals = [f"{ID} AS id" if x == "id" else f"NULL AS {x}" if x == "graph_json" else f"json_extract(j.as_image, '$.\"{x}\"') AS {x}" for x in cols]
        c.execute("DROP VIEW IF EXISTS temp.waiting")
        c.execute(f"""CREATE TEMP VIEW waiting AS SELECT {', '.join(vals)} FROM queue q JOIN job_info j ON j.id = q.id
                      WHERE q.state = '{JOB.WAITING}' AND j.as_image IS NOT NULL""")
        _made.conn = c
    queue.describe(c, queue.AT_A_LOOK)  # a short queue is read whole by looking at it; a long one by the background
    return TABLE


def graph(c: sqlite3.Connection, card: int) -> str | None:
    """A waiting job's workflow as its card describes it (its card's id), worked out from its row of the queue: the
    table does not keep it."""
    r = c.execute(f"SELECT q.rowid AS card, q.*, {placeholders.SIG} FROM queue q WHERE q.rowid = ? AND q.state = '{JOB.WAITING}'", (-card,)).fetchone()
    return placeholders.values(r)[0]["graph_json"] if r else None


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
    return prompt_hash in prompts(c, profile)


def prompts(c: sqlite3.Connection, profile: int) -> set[str]:
    """The prompts a job waits for in a space: asked once, for a loop over many."""
    return {r[0] for r in c.execute(f"SELECT DISTINCT prompt_hash FROM {table(c)} WHERE profile = ? AND prompt_hash IS NOT NULL", (profile,))}


def shown(f) -> bool:
    """The gallery was asked for the waiting jobs too ("Queued" on, and not the trash or the missing files)."""
    from .attributes.modules.core_status import shown as switches
    return switches(f.extra)[1] and not f.missing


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
