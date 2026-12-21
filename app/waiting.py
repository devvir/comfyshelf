"""The jobs waiting in the queue, read as the images they will be.

A waiting job is a row of the queue and nothing else. When something asks about waiting jobs as images (the gallery
with "Queued" on, the Attributes window opened on jobs, a rating given to one), they are read here: each job's
workflow says what its image will have, and those values are put in a table in memory with the columns of the images
table. The gallery's own filters, order and cards then work on that table as they do on images. Nothing is written
to the library, and nothing is read until it is asked for.

A waiting job's card has a negative id (ID): no image has one, and it is the same for as long as the job waits. A
job that starts gets a row of the images table (placeholders.py) with an id of its own.

What a job's workflow says is worked out once for each job and kept with it in the queue (queue.describe: a job's
workflow does not change). The table belongs to one database connection and is filled again only when the waiting
jobs are not the ones it holds, from what was kept, by the database alone."""
from __future__ import annotations

import sqlite3
import threading

from . import placeholders
from .states import JOB

TABLE = "temp.waiting"
ID = "-q.rowid"  # a waiting job's id as a card, from its row of the queue

_held = threading.local()        # .conn (the connection itself: an id() can be a new connection's once the old one is
                                 # gone), .mark, .jobs ({job: card}): what this thread's connection has in its table


def _mark(c: sqlite3.Connection) -> tuple:
    """Which jobs wait, in a few numbers read from indexes alone (ix_queue_waiting, ix_queue_unread): a new job, one
    that started, was cancelled or went back in line each changes them, and so does a job read for the first time
    (queue.describe). When each was queued is among them: row numbers alone are used again once the queue is
    emptied, and the jobs queued after that would look like the ones before."""
    return (*c.execute(f"""SELECT COUNT(*), TOTAL(rowid), TOTAL(rowid * rowid), TOTAL(created_at), MAX(created_at)
                           FROM queue INDEXED BY ix_queue_waiting WHERE state = '{JOB.WAITING}'""").fetchone(),
            c.execute(f"SELECT COUNT(*) FROM queue INDEXED BY ix_queue_unread WHERE state = '{JOB.WAITING}' AND summary IS NULL").fetchone()[0])


def _insert(c: sqlite3.Connection, where: str, args: list) -> None:
    """The jobs' cards into this connection's table, from what was kept of each (queue.as_image): by the database
    itself, no job's workflow read again."""
    cols = [r[1] for r in c.execute(f"PRAGMA {TABLE.split('.')[0]}.table_info(waiting)")]
    vals = [f"{ID}" if x == "id" else "NULL" if x == "graph_json" else f"json_extract(q.as_image, '$.\"{x}\"')" for x in cols]
    c.execute(f"""INSERT INTO {TABLE}({','.join(cols)}) SELECT {','.join(vals)} FROM queue q
                  WHERE q.state = '{JOB.WAITING}' AND q.as_image IS NOT NULL AND {where}""", args)


def table(c: sqlite3.Connection) -> str:
    """The table of the waiting jobs, as they are now. Its name, to read FROM. Brought up to date only when the
    waiting jobs changed, and then only by the jobs that came and went. A job is in it once it has been read
    (queue.describe): the first in line are read here, the rest in the background, and they join it as they are."""
    from . import queue
    mark = _mark(c)
    if getattr(_held, "conn", None) is c and getattr(_held, "mark", None) == mark:
        return TABLE
    if mark[-1] and queue.describe(c):  # the first in line, if not read yet
        mark = _mark(c)
    c.execute("CREATE TEMP TABLE IF NOT EXISTS waiting AS SELECT * FROM main.images WHERE 0")
    c.execute("CREATE INDEX IF NOT EXISTS temp.waiting_id ON waiting(id)")
    c.execute("CREATE INDEX IF NOT EXISTS temp.waiting_sha ON waiting(sha256)")
    c.execute("CREATE INDEX IF NOT EXISTS temp.waiting_prompt ON waiting(prompt_hash)")
    held: dict[str, int] = _held.jobs if getattr(_held, "conn", None) is c else {}  # job id -> its card's id
    if c.execute(f"SELECT COUNT(*) FROM {TABLE}").fetchone()[0] != len(held):  # another connection's, or not as thought
        c.execute(f"DELETE FROM {TABLE}")
        held = {}
    now = {r[0]: r[1] for r in c.execute(f"SELECT q.id, {ID} FROM queue q WHERE q.state = '{JOB.WAITING}' AND q.as_image IS NOT NULL")}
    gone = [held.pop(j) for j in list(held) if j not in now]
    if gone:
        c.executemany(f"DELETE FROM {TABLE} WHERE id = ?", [(x,) for x in gone])
    new = [j for j in now if j not in held]
    if len(new) > len(now) // 2:  # most of them: all at once
        c.execute(f"DELETE FROM {TABLE}")
        _insert(c, "1", [])
    else:
        for at in range(0, len(new), 500):
            part = new[at:at + 500]
            _insert(c, f"q.id IN ({','.join('?' * len(part))})", part)
    c.commit()  # (only this connection's table in memory was written)
    _held.conn, _held.jobs, _held.mark = c, now, mark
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
