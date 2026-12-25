"""The image a job is making, in the gallery: a job that is running has a row of the images table in the queued
state (images.missing = QUEUED), with what its image will have: its settings (from its workflow), its prompt and so
its collection, tags and the other attributes set on the prompt. Its card shows the picture as it forms. When the
job's file arrives, the scanner turns that row into the image (arrived): same id, so its card stays where it is. A
job that failed, was cancelled, or is done without a file loses its row.

A job that waits has no row: it is in the queue and nowhere else. The gallery reads the waiting jobs when it is
asked to show them (waiting.py).

sync() keeps the rows as the running jobs are: one or two rows, looked at on every queue tick."""
from __future__ import annotations

import json
import sqlite3
import time

from .states import IMG, JOB

QUEUED = IMG.QUEUED        # images.missing: a job's image, not generated yet
PREFIX = "job-"            # its sha256 column: the job's id after this (no file, so no content hash yet)
ARRIVES_WITHIN = 30        # s a finished job's file may take to arrive; after that its row goes


def sha_of(job_id: str) -> str:
    return PREFIX + job_id


def job_of(sha: str | None) -> str | None:
    """The job a queued row stands for (None: an image)."""
    return sha[len(PREFIX):] if sha and sha.startswith(PREFIX) else None


def values(row) -> tuple[dict, dict | None]:
    """What a job's image will have, as columns of the images table, and its settings as read from its workflow.
    row: the job (queue), with sig where its signature is known."""
    from . import comfymeta, db, live, made, media, workflow
    ran = json.loads(row["graph"])
    extra = row["extra"] if "extra" in row.keys() else None
    said = made.read_extra(extra)  # an enhance job: described as its image will be (made.py)
    like = None if said else made.like_of(extra)  # a job with no prompt of its own (a video smoothed, recoloured): described as its source, as its file will be
    graph = said[0] if said else like or ran
    try:
        meta = comfymeta.parse_graph(graph)
    except Exception:  # noqa: BLE001 - a workflow we don't understand: shown without its settings
        meta = None
    w, _, hgt = (f"{said[1][0]}×{said[1][1]}" if said and said[1] else live._latent_size(graph) or "").partition("×")
    at = row["created_at"] or time.time()
    vals = db.meta_values(meta)
    vals.update(sha256=sha_of(row["id"]), size=0, mtime_ns=0, path=f"job:{row['id']}", missing=QUEUED, width=int(w) if w.isdigit() else None,
                height=int(hgt) if hgt.isdigit() else None, made_at=at, first_seen=at, last_seen=at, parse_error=None,
                graph_json=json.dumps(graph), gen_sig=(row["sig"] if "sig" in row.keys() else None) or workflow.signature(ran if like else graph), profile=row["profile"],
                kind=media.kind_of_graph(ran))
    return vals, meta


SIG = "(SELECT s.gen_sig FROM submissions s WHERE s.prompt_id = q.id LIMIT 1) AS sig"  # as it was sent: not worked out a second time


def _insert(c: sqlite3.Connection, row) -> int:
    from . import db
    from .attributes import creation
    vals, meta = values(row)
    now = time.time()
    # an image being generated dates from when its job started, or from the newest image made if that is later (one
    # that finished since): by date it is the newest. Images that arrive later move it up too (db.SCHEMA's trigger)
    newest = c.execute(f"SELECT MAX(made_at) FROM images WHERE profile = ? AND missing = {IMG.PRESENT}", (row["profile"],)).fetchone()[0]
    vals.update(made_at=max(row["started_at"] or now, (newest or 0) + db.AHEAD), first_seen=now, last_seen=now)
    cur = c.execute(f"INSERT INTO images({','.join(vals)}) VALUES ({','.join('?' * len(vals))})", tuple(vals.values()))
    db.remember_prompt(c, meta, row["profile"])
    creation.computed(c, vals["sha256"], vals.get("prompt_hash"), row["profile"], {**vals, "meta": meta})
    return cur.lastrowid


def _due(c: sqlite3.Connection) -> tuple[list, list]:
    """(the running jobs that need a row, the rows with nothing left to wait for)."""
    from .jobqueue import MAKES_CARD
    # a job of a second or two may have its file in before its first tick: its image is there, and needs no row
    add = c.execute(f"""SELECT q.rowid AS card, q.*, {SIG} FROM queue q WHERE q.state = '{JOB.RUNNING}' AND {MAKES_CARD}
                        AND NOT EXISTS (SELECT 1 FROM images i WHERE i.sha256 = '{PREFIX}' || q.id)
                        AND NOT EXISTS (SELECT 1 FROM images i WHERE i.job = q.id AND i.missing != {QUEUED})""").fetchall()
    drop = c.execute(f"""SELECT i.id, i.profile, i.sha256, (SELECT q.state FROM queue q WHERE q.id = substr(i.sha256, {len(PREFIX) + 1})) AS state,
                         (SELECT q.rowid FROM queue q WHERE q.id = substr(i.sha256, {len(PREFIX) + 1})) AS card
                         FROM images i WHERE i.missing = {QUEUED} AND (NOT EXISTS (
                           SELECT 1 FROM queue q WHERE q.id = substr(i.sha256, {len(PREFIX) + 1})
                           AND (q.state = '{JOB.RUNNING}' OR (q.state = '{JOB.DONE}' AND q.finished_at > ?)))
                         OR EXISTS (SELECT 1 FROM images j WHERE j.job = substr(i.sha256, {len(PREFIX) + 1}) AND j.missing != {QUEUED}))""",
                     (time.time() - ARRIVES_WITHIN,)).fetchall()  # (the last: its job's image came in some other way)
    return add, drop


def _apply(c: sqlite3.Connection, add: list, drop: list) -> tuple[dict, dict, dict, dict]:
    """The rows added and dropped, for each space, and the cards they had and have (what sync says of them)."""
    # was: [the card it had, the card it has now] for each job that changed card: a waiting job's (waiting.py) and the
    # row of the image it is generating. The page moves its side panel and its selection from one to the other
    added: dict[int, list[int]] = {}
    was: dict[int, list[list[int]]] = {}
    for row in add:
        new = _insert(c, row)
        added.setdefault(row["profile"], []).append(new)
        was.setdefault(row["profile"], []).append([-row["card"], new])
    gone: dict[int, list[int]] = {}
    back: dict[int, list[list[int]]] = {}
    for r in drop:
        _drop(c, r["id"], r["sha256"], r["profile"], waits=r["state"] == JOB.WAITING)
        gone.setdefault(r["profile"], []).append(r["id"])
        if r["state"] == JOB.WAITING and r["card"] is not None:  # back in line: its card is the waiting job's again
            back.setdefault(r["profile"], []).append([r["id"], -r["card"]])
    return added, was, gone, back


def sync(c: sqlite3.Connection) -> bool:
    """The rows as the running jobs are now: one for each job running (or done less than ARRIVES_WITHIN ago, its
    file on its way), none for anything else. True when something changed."""
    from . import db, events
    if not any(_due(c)):  # nearly every tick: nothing to write, so nobody's turn is taken
        return False
    # read again with the turn to write: a job's file that arrived meanwhile (the scanner's, on another thread) has
    # turned the row into its image, which must not be dropped, nor given a second row
    db.begin(c)
    try:
        added, was, gone, back = _apply(c, *_due(c))
        c.commit()
    except BaseException:
        c.rollback()
        raise
    if not added and not gone:
        return False
    told = events.origin.set(None)  # the queue's doing, whoever's request ran this: every page reads its gallery again
    try:
        for profile, ids in added.items():
            events.emit("image.queued", profile, ids=ids, was=was.get(profile, []))
        for profile, ids in gone.items():
            events.emit("image.gone", profile, ids=ids, how="unqueued", was=back.get(profile, []))
    finally:
        events.origin.reset(told)
    return True


def _drop(c: sqlite3.Connection, iid: int, sha: str, profile: int, waits: bool = False) -> None:
    """waits: the job is back in line (stopped to run later). What it was given of its own stays with it."""
    if not waits:
        c.execute("DELETE FROM attribute_values WHERE profile = ? AND kind = 'image' AND target = ?", (profile, sha))
    c.execute("DELETE FROM images WHERE id = ?", (iid,))


def arrived(c: sqlite3.Connection, sig: str | None, profile: int, vals: dict) -> int | None:
    """A new file of a job that has a queued row: the row becomes the image (its id kept), with what was given to it
    while it was queued (stars) moved to the image. Its id; None when no queued row waits for it."""
    r = c.execute(f"SELECT id, sha256 FROM images WHERE missing = {QUEUED} AND sha256 = ?", (sha_of(vals["job"]),)).fetchone() if vals.get("job") else None
    if r is None and sig:  # a file from before names carried the job: its job's row by what it was made with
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
