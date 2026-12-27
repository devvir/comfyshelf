"""Failed jobs, kept until someone has seen to them. A job that fails stays in the queue's table as it was (its
workflow, what it was given, its error in full), and is not trimmed with the other finished jobs: a queue that runs
unattended loses nothing. From here a failed job is queued again as it is, opened as a new task or on the canvas
(it is a job like any other: the same id), or dismissed. Jobs that failed the same way are listed together."""
from __future__ import annotations

import time

from . import db, events, jobqueue, jobvalues, live, prefs, queue, side
from .states import ACTIVE, JOB, sql_in

# what a job failed of, as its group is named: its error's first line, cut
_LINE = "substr(coalesce(error, ''), 1, min(200, instr(coalesce(error, '') || char(10), char(10)) - 1))"
NO_SPACE = "The disk was full."
# (a full disk is one cause, though each job's error may name the file it was writing)
FIRST = f"CASE WHEN {_LINE} LIKE '%No space left on device%' THEN '{NO_SPACE}' ELSE {_LINE} END"


# the failed jobs that are kept: the cards' own, an Inspect job among them (it holds a card, and says why it could not
# look). A quick job of the side engines, a prompt helper's or a preview's made nothing to keep: asked for again from
# where it was asked.
KEPT = f"state = '{JOB.FAILED}' AND coalesce(lane, '') != '{side.LANE}' AND coalesce(source, '') NOT IN ('{jobqueue.TEXT_ONLY}', '{jobqueue.PREVIEW}')"


def _where(only: int | None, error: str | None = None) -> tuple[str, list]:
    """The failed jobs of one space (None: every space's), of one way of failing (None: any)."""
    w, args = KEPT, []
    if only is not None:
        w, args = w + " AND profile = ?", [only]
    if error is not None:
        w, args = w + f" AND {FIRST} = ?", [*args, error]
    return w, args


def count(c, only: int | None) -> int:
    w, args = _where(only)
    return c.execute(f"SELECT COUNT(*) FROM queue WHERE {w}", args).fetchone()[0]


# a job New task can open: one that makes an image or a video (it has a sampler). An Inspect job, or any other that
# only looks at a picture, has nothing New task could show: it is queued again, or opened on the canvas
MAKES = "EXISTS (SELECT 1 FROM job_info i WHERE i.id = queue.id AND json_extract(i.d_settings, '$[2]') IS NOT NULL)"


def _described(c, w: str, args: list) -> None:
    """What each of these failed jobs is (queue.describe: its summary, kept with it), for those not said yet: MAKES reads it."""
    new = [r[0] for r in c.execute(f"SELECT id FROM queue WHERE {w} AND id NOT IN (SELECT id FROM job_info)", args)]
    for ch in _chunks(new):
        queue.describe(c, None, ch)


def groups(c, only: int | None) -> list[dict]:
    """Each way jobs failed: its error's first line, how many jobs (tasks: how many of them New task can open), when
    the last one failed. Newest first."""
    w, args = _where(only)
    _described(c, w, args)
    return [{"error": r[0] or "The engine reported an error.", "key": r[0], "n": r[1], "last": r[2], "tasks": r[3] or 0} for r in c.execute(
        f"SELECT {FIRST} AS e, COUNT(*), MAX(finished_at) AS last, SUM({MAKES}) FROM queue WHERE {w} GROUP BY e ORDER BY last DESC", args)]


def jobs(c, only: int | None, error: str | None, offset: int = 0, limit: int = 50) -> list[dict]:
    """A page of the failed jobs (of one group), newest first, as the Queue shows a job, with its error whole."""
    w, args = _where(only, error)
    rows = c.execute(f"SELECT {jobqueue.LIGHT} FROM queue WHERE {w} ORDER BY finished_at DESC, id LIMIT ? OFFSET ?", [*args, int(limit), int(offset)]).fetchall()
    queue.describe(c, None, [r["id"] for r in rows])
    names = live.names(c)
    return [{"id": r["id"], "state": JOB.FAILED, "status": "error", "error": r["error"], "finished": r["finished_at"], "engine": r["engine"],
             "source": r["source"] or "ComfyShelf", **(what := queue._public(queue._what(c, r["id"]), names)), "remake": bool(what.get("sampler"))}
            for r in rows]


def ids(c, only: int | None, error: str | None = None, tasks: bool = False) -> list[str]:
    """The failed jobs' ids (of one group). tasks: only those New task can open."""
    w, args = _where(only, error)
    if tasks:
        _described(c, w, args)
    return [r[0] for r in c.execute(f"SELECT id FROM queue WHERE {w}{' AND ' + MAKES if tasks else ''} ORDER BY finished_at, id", args)]


def _chunks(ids_: list[str]):
    for i in range(0, len(ids_), 900):
        yield ids_[i:i + 900]


def again(c, ids_: list[str], front: bool = False) -> int:
    """These failed jobs wait again, as they were (the same jobs: what was made from them is still found), at the
    end of the line or at its top, in the order they failed. How many."""
    n = 0
    with jobqueue._lock:
        have = [x for ch in _chunks(ids_) for x in (r[0] for r in c.execute(
            f"SELECT id FROM queue WHERE state = '{JOB.FAILED}' AND id IN ({','.join('?' * len(ch))}) ORDER BY finished_at, id", ch))]
        if not have:
            return 0
        at = jobqueue._top(c) - len(have) + 1 if front else jobqueue._bottom(c)
        c.executemany(f"""UPDATE queue SET state = '{JOB.WAITING}', position = ?, started_at = NULL, finished_at = NULL, engine = NULL, why = NULL,
                          error = NULL, skips = 0, retried = 0, care = NULL, created_at = ? WHERE id = ? AND state = '{JOB.FAILED}'""",
                      [(at + i, time.time(), x) for i, x in enumerate(have)])
        for x, kept in [tuple(r) for ch in _chunks(have) for r in c.execute(f"SELECT id, given FROM queue WHERE given IS NOT NULL AND id IN ({','.join('?' * len(ch))})", ch)]:
            jobvalues.given_back(c, x, kept)
        for ch in _chunks(have):
            c.execute(f"UPDATE queue SET given = NULL WHERE id IN ({','.join('?' * len(ch))})", ch)
            c.execute(f"UPDATE submissions SET status = 'queued', error = NULL WHERE status = 'error' AND prompt_id IN ({','.join('?' * len(ch))})", ch)
        n = len(have)
        c.commit()
    events.emit("job.queued", ids=have[:200])
    events.emit("queue.changed")
    jobqueue.wake()
    return n


def dismiss(c, ids_: list[str]) -> int:
    """These failed jobs are no longer kept. How many."""
    n = 0
    for ch in _chunks(ids_):
        marks = ",".join("?" * len(ch))
        gone = [r[0] for r in c.execute(f"SELECT id FROM queue WHERE state = '{JOB.FAILED}' AND id IN ({marks})", ch)]
        if not gone:
            continue
        c.execute(f"DELETE FROM job_info WHERE id IN ({marks}) AND id NOT IN (SELECT id FROM queue WHERE state IN {sql_in(ACTIVE)})", ch)
        c.execute(f"DELETE FROM inspect_jobs WHERE prompt_id IN ({','.join('?' * len(gone))})", gone)  # (an Inspect job's: what it was for, kept for Queue again)
        n += c.execute(f"DELETE FROM queue WHERE state = '{JOB.FAILED}' AND id IN ({marks})", ch).rowcount
    c.commit()
    if n:
        events.emit("queue.changed")
    return n


def trim(c) -> None:
    """No more failed jobs than the setting keeps: the oldest go (not committed: the queue's own trim calls this)."""
    kept = int(prefs.now().comfy.failed.kept)
    if c.execute(f"SELECT COUNT(*) FROM queue WHERE state = '{JOB.FAILED}'").fetchone()[0] <= kept:  # from the index: at every job's end, no row is read
        return
    over = [r[0] for r in c.execute(f"SELECT id FROM queue WHERE {KEPT} ORDER BY finished_at DESC, id LIMIT -1 OFFSET ?", (kept,))]
    for ch in _chunks(over):
        marks = ",".join("?" * len(ch))
        c.execute(f"DELETE FROM job_info WHERE id IN ({marks})", ch)
        c.execute(f"DELETE FROM inspect_jobs WHERE prompt_id IN ({marks})", ch)
        c.execute(f"DELETE FROM queue WHERE id IN ({marks})", ch)


__all__ = ["again", "count", "db", "dismiss", "groups", "ids", "jobs", "trim"]
