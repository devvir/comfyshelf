"""The image being made, as the gallery would list it: the running job's image (or a job just finished, until its
file arrives) put into the library as if it had arrived, inside a transaction that is rolled back. Everything that
decides where an image shows (the filters, the order, the stacks) then decides it for this one too, with the
values it will have: its prompt's, what its job gives it (collection, tags, stars), what modules work out."""
from __future__ import annotations

import json
import sqlite3
import time
from collections.abc import Iterator
from contextlib import contextmanager

from . import comfymeta, db, jobqueue, live, workflow
from .attributes import creation

ARRIVES_WITHIN = 30  # s a finished job's image may take to arrive; after that it is not shown as being made


class _Held(sqlite3.Connection):
    """A connection whose commits are not: what is done on it is rolled back at the end."""

    def commit(self) -> None:  # noqa: D102 - nothing done here is kept
        pass


def _job(c: sqlite3.Connection, prompt_id: str, profile: int):
    row = c.execute("SELECT * FROM queue WHERE id = ? AND profile = ?", (prompt_id, profile)).fetchone()
    if row is None or row["state"] not in ("running", "done"):
        return None
    if row["state"] == "running" and live.running_now() != row["id"]:
        return None  # handed to the engine, which is busy with something else
    if row["state"] == "done" and (time.time() - (row["finished_at"] or 0) > ARRIVES_WITHIN or _arrived(c, row)):
        return None  # here already (even if deleted since), or not coming
    return row


def _arrived(c: sqlite3.Connection, row) -> bool:
    sig = workflow.signature(json.loads(row["graph"]))
    return c.execute("SELECT 1 FROM images WHERE gen_sig = ? AND profile = ? LIMIT 1", (sig, row["profile"])).fetchone() is not None


@contextmanager
def as_if_made(prompt_id: str | None, profile: int) -> Iterator[tuple[sqlite3.Connection, int | None]]:
    """(a connection, the id the image being made has on it); (the usual connection, None) when that job is not
    being made in this space."""
    c = db.connect()
    row = _job(c, prompt_id, profile) if prompt_id else None
    if row is None:
        yield c, None
        return
    h = sqlite3.connect(db._path, timeout=30, factory=_Held, isolation_level=None)
    h.row_factory = sqlite3.Row
    h.create_function("natkey", 1, db.natkey, deterministic=True)  # the gallery's orders use it
    try:
        h.execute("BEGIN")
        fake = _insert(h, row, profile)
        yield h, fake
    finally:
        h.execute("ROLLBACK")
        h.close()


def _insert(c: sqlite3.Connection, row, profile: int) -> int:
    graph = json.loads(row["graph"])
    try:
        meta = comfymeta.parse_graph(graph)
    except Exception:  # noqa: BLE001 - a workflow we don't understand: shown without its settings
        meta = None
    w, _, hgt = (live._latent_size(graph) or "").partition("×")
    now, sha = time.time(), f"making-{row['id']}"
    vals = db.meta_values(meta)
    vals.update(sha256=sha, size=0, mtime_ns=0, path=f"being made/{row['id']}.png", missing=0, width=int(w) if w.isdigit() else None,
                height=int(hgt) if hgt.isdigit() else None, made_at=now, first_seen=now, last_seen=now, parse_error=None,
                graph_json=row["graph"], gen_sig=workflow.signature(graph), profile=profile)
    cur = c.execute(f"INSERT INTO images({','.join(vals)}) VALUES ({','.join('?' * len(vals))})", tuple(vals.values()))
    db.remember_prompt(c, meta, profile)
    creation.arrived(c, sha, vals.get("prompt_hash"), vals["gen_sig"], profile, jobqueue.own_labels(row))
    creation.computed(c, sha, vals.get("prompt_hash"), profile, {**vals, "meta": meta})
    return cur.lastrowid
