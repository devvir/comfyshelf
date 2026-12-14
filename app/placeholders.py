"""Queued jobs in the gallery: each job waiting to run, or running, is a row of the images table in the queued state
(images.missing = QUEUED), with what its image will have: its settings (from its workflow), its prompt and so its
collection, tags and the other attributes set on the prompt. Every filter, sort, group and count then works on it as
on an image. When the job's file arrives, the scanner turns that row into the image (arrived): same id, so its card
stays where it is. A job cancelled, failed, or done without a file loses its row.

sync() keeps the rows as the queue is: called on every queue tick (twice a second) and after the queue changes, so
nothing is kept in step by hand."""
from __future__ import annotations

import json
import sqlite3
import time

from .states import ACTIVE, IMG, JOB, sql_in

QUEUED = IMG.QUEUED        # images.missing: a job's image, not generated yet
PREFIX = "job-"            # its sha256 column: the job's id after this (no file, so no content hash yet)
ARRIVES_WITHIN = 30        # s a finished job's file may take to arrive; after that its row goes


def sha_of(job_id: str) -> str:
    return PREFIX + job_id


def job_of(sha: str | None) -> str | None:
    """The job a queued row stands for (None: an image)."""
    return sha[len(PREFIX):] if sha and sha.startswith(PREFIX) else None


def _insert(c: sqlite3.Connection, row) -> int:
    from . import comfymeta, db, live, workflow
    from .attributes import creation
    from . import made
    ran = json.loads(row["graph"])
    said = made.read_extra(row["extra"] if "extra" in row.keys() else None)  # an enhance job: described as its image will be (made.py)
    graph = said[0] if said else ran
    try:
        meta = comfymeta.parse_graph(graph)
    except Exception:  # noqa: BLE001 - a workflow we don't understand: shown without its settings
        meta = None
    w, _, hgt = (f"{said[1][0]}×{said[1][1]}" if said and said[1] else live._latent_size(graph) or "").partition("×")
    sha, now = sha_of(row["id"]), time.time()
    vals = db.meta_values(meta)
    vals.update(sha256=sha, size=0, mtime_ns=0, path=f"job:{row['id']}", missing=QUEUED, width=int(w) if w.isdigit() else None,
                height=int(hgt) if hgt.isdigit() else None, made_at=row["created_at"] or now, first_seen=now, last_seen=now, parse_error=None,
                graph_json=json.dumps(graph), gen_sig=row["sig"] or workflow.signature(graph), profile=row["profile"])
    cur = c.execute(f"INSERT INTO images({','.join(vals)}) VALUES ({','.join('?' * len(vals))})", tuple(vals.values()))
    db.remember_prompt(c, meta, row["profile"])
    creation.computed(c, sha, vals.get("prompt_hash"), row["profile"], {**vals, "meta": meta})
    return cur.lastrowid


def sync(c: sqlite3.Connection) -> bool:
    """The queued rows as the queue is now: one for each job waiting or running (or done less than ARRIVES_WITHIN
    ago, its file on its way), none for anything else. True when something changed."""
    from . import events
    added: dict[int, list[int]] = {}
    # (sig: the job's signature as it was sent, where New task or Enhance sent it: not worked out a second time)
    for row in c.execute(f"""SELECT q.*, (SELECT s.gen_sig FROM submissions s WHERE s.prompt_id = q.id LIMIT 1) AS sig FROM queue q WHERE q.state IN {sql_in(ACTIVE)}
                             AND NOT EXISTS (SELECT 1 FROM images i WHERE i.sha256 = '{PREFIX}' || q.id)""").fetchall():
        added.setdefault(row["profile"], []).append(_insert(c, row))
    # an image being generated dates from when its job started: by date it is the newest, ahead of what finished
    # while it waited (a waiting one keeps the time it was queued)
    # (a queued row's job is found by the job's id, cut from the row's sha: the queue's own index. Matched the other
    # way round, by the sha built from each job's id, every queued row was compared with every job: with thousands
    # waiting, seconds of work at every tick and at every job queued)
    began = c.execute(f"""SELECT i.id, i.profile, q.started_at FROM queue q JOIN images i ON i.sha256 = '{PREFIX}' || q.id
                          WHERE q.state = '{JOB.RUNNING}' AND q.started_at IS NOT NULL AND i.missing = {QUEUED}
                          AND q.started_at IS NOT i.made_at""").fetchall()
    for iid, _profile, at in began:
        c.execute("UPDATE images SET made_at = ? WHERE id = ?", (at, iid))
    gone: dict[int, list[int]] = {}
    for r in c.execute(f"""SELECT i.id, i.profile, i.sha256 FROM images i WHERE i.missing = {QUEUED} AND NOT EXISTS (
                             SELECT 1 FROM queue q WHERE q.id = substr(i.sha256, {len(PREFIX) + 1})
                             AND (q.state IN {sql_in(ACTIVE)} OR (q.state = '{JOB.DONE}' AND q.finished_at > ?)))""", (time.time() - ARRIVES_WITHIN,)).fetchall():
        _drop(c, r["id"], r["sha256"], r["profile"])
        gone.setdefault(r["profile"], []).append(r["id"])
    if not added and not gone and not began:
        return False
    c.commit()
    told = events.origin.set(None)  # the queue's doing, whoever's request ran this: every page reads its gallery again
    try:
        for profile, ids in added.items():
            events.emit("image.queued", profile, ids=ids)
        for profile, ids in gone.items():
            events.emit("image.gone", profile, ids=ids, how="unqueued")
        for iid, profile, _at in began:
            events.emit("image.changed", profile, ids=[iid], what="made")
    finally:
        events.origin.reset(told)
    return True


def _drop(c: sqlite3.Connection, iid: int, sha: str, profile: int) -> None:
    c.execute("DELETE FROM attribute_values WHERE profile = ? AND kind = 'image' AND target = ?", (profile, sha))
    c.execute("DELETE FROM images WHERE id = ?", (iid,))


def arrived(c: sqlite3.Connection, sig: str | None, profile: int, vals: dict) -> int | None:
    """A new file of a job that has a queued row: the row becomes the image (its id kept), with what was given to it
    while it was queued (stars) moved to the image. Its id; None when no queued row waits for it."""
    if not sig:
        return None
    r = c.execute(f"SELECT id, sha256 FROM images WHERE missing = {QUEUED} AND gen_sig = ? AND profile = ? ORDER BY id LIMIT 1", (sig, profile)).fetchone()
    if r is None:
        return None
    from . import attributes
    worked_out = [a.id for a in attributes.all() if a.hooks.compute]  # worked out again from the file
    if worked_out:
        c.execute(f"DELETE FROM attribute_values WHERE profile = ? AND kind = 'image' AND target = ? AND attr IN ({','.join('?' * len(worked_out))})",
                  (profile, r["sha256"], *worked_out))
    sets = ", ".join(f"{k} = ?" for k in vals)
    c.execute(f"UPDATE images SET {sets} WHERE id = ?", (*vals.values(), r["id"]))
    c.execute("UPDATE OR IGNORE attribute_values SET target = ? WHERE profile = ? AND kind = 'image' AND target = ?", (vals["sha256"], profile, r["sha256"]))
    c.execute("DELETE FROM attribute_values WHERE profile = ? AND kind = 'image' AND target = ?", (profile, r["sha256"]))
    return r["id"]
