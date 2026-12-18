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

_read: dict[str, dict] = {}      # job id -> its image's columns (without the workflow: graph() reads it from the queue)
_reading = threading.Lock()      # _read is shared by every request's thread
_held = threading.local()        # .conn (the connection itself: an id() can be a new connection's once the old one is
                                 # gone), .mark, .jobs ({job: card}): what this thread's connection has in its table


def _mark(c: sqlite3.Connection) -> tuple:
    """Which jobs wait, in a few numbers read from an index alone (ix_queue_waiting): a new job, one that started, was
    cancelled or went back in line each changes them. When each was queued is among them: row numbers alone are
    used again once the queue is emptied, and the jobs queued after that would look like the ones before."""
    return tuple(c.execute(f"""SELECT COUNT(*), TOTAL(rowid), TOTAL(rowid * rowid), TOTAL(created_at), MAX(created_at)
                               FROM queue INDEXED BY ix_queue_waiting WHERE state = '{JOB.WAITING}'""").fetchone())


def table(c: sqlite3.Connection) -> str:
    """The table of the waiting jobs, as they are now. Its name, to read FROM. Brought up to date only when the
    waiting jobs changed, and then only by the jobs that came and went."""
    mark = _mark(c)
    if getattr(_held, "conn", None) is c and getattr(_held, "mark", None) == mark:
        return TABLE
    c.execute("CREATE TEMP TABLE IF NOT EXISTS waiting AS SELECT * FROM main.images WHERE 0")
    c.execute("CREATE INDEX IF NOT EXISTS temp.waiting_id ON waiting(id)")
    c.execute("CREATE INDEX IF NOT EXISTS temp.waiting_sha ON waiting(sha256)")
    c.execute("CREATE INDEX IF NOT EXISTS temp.waiting_prompt ON waiting(prompt_hash)")
    held: dict[str, int] = _held.jobs if getattr(_held, "conn", None) is c else {}  # job id -> its card's id
    if c.execute(f"SELECT COUNT(*) FROM {TABLE}").fetchone()[0] != len(held):  # another connection's, or not as thought
        c.execute(f"DELETE FROM {TABLE}")
        held = {}
    from .jobqueue import MAKES_CARD
    ids = [r[0] for r in c.execute(f"SELECT id FROM queue WHERE state = '{JOB.WAITING}' AND {MAKES_CARD}")]
    now = set(ids)
    new = [i for i in ids if i not in held]
    with _reading:
        unread = [i for i in new if i not in _read]
    for at in range(0, len(unread), 500):
        part = unread[at:at + 500]
        got = {row["id"]: {**placeholders.values(row)[0], "id": -row["card"], "graph_json": None}
               for row in c.execute(f"SELECT q.rowid AS card, q.*, {placeholders.SIG} FROM queue q WHERE q.id IN ({','.join('?' * len(part))})", part).fetchall()}
        with _reading:
            _read.update(got)
    with _reading:
        rows = [_read[i] for i in new if i in _read]
        if len(_read) > len(ids) + 2000:  # jobs that left the queue: forgotten now and then
            for k in [k for k in list(_read) if k not in now]:
                _read.pop(k, None)
    gone = [held.pop(j) for j in list(held) if j not in now]
    if gone:
        c.executemany(f"DELETE FROM {TABLE} WHERE id = ?", [(x,) for x in gone])
    if rows:
        cols = list(rows[0])
        c.executemany(f"INSERT INTO {TABLE}({','.join(cols)}) VALUES ({','.join('?' * len(cols))})", [tuple(r[k] for k in cols) for r in rows])
        held |= {i: _read[i]["id"] for i in new if i in _read}
    c.commit()  # (only this connection's table in memory was written)
    _held.conn, _held.jobs, _held.mark = c, held, mark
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
