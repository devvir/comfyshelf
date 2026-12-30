"""ComfyShelf's own queue. Jobs wait in the database, in order; an engine is handed one at a time, when it has
nothing running. A machine with several cards has an engine for each (engines.py), so as many jobs run at once;
which waiting job a free engine takes is dispatch.pick's to say. So the queue survives restarts, and moving, pausing,
stopping and cancelling are database work: nothing is taken out of ComfyUI and put back.

A job keeps one id from the moment it is queued: the engine runs it under that id (ComfyUI takes a client's
prompt_id), so submissions, the live preview and the canvas's run status all see the same job.

States: waiting (in line), running (handed to the engine), done, failed, cancelled. Finished jobs stay
for the Queue tab's list of what ran; the oldest are trimmed."""
from __future__ import annotations

import contextlib
import functools
import json
import re
import threading
import time
import uuid
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import care, comfy, db, dispatch, engines, events, measures, room, steps
from .states import ACTIVE, ENDED, IMG, JOB, sql_in

KEEP_FINISHED = 300
WHY_PAUSED = "queue_paused_why"  # settings key
_lock = threading.RLock()


def paused(c) -> bool:
    return db.get_setting(c, "queue_paused") == "1"


def on_hold(c) -> bool:
    """No job is handed out now: the queue is paused, or a disk has no room for what jobs make (room.py)."""
    return paused(c) or room.short() is not None


def why_held(c) -> str | None:
    """Why no job starts, when it was not someone pausing the queue."""
    return room.short() or (db.get_setting(c, WHY_PAUSED) or None if paused(c) else None)


def set_paused(c, on: bool, client=None, why: str = "") -> bool:
    """The queue paused, or going again. why: a sentence, when nobody asked for it. client (or the engines): on resuming, the next jobs are handed over at once."""
    db.set_setting(c, "queue_paused", "1" if on else "0")
    db.set_setting(c, WHY_PAUSED, why if on else "")
    c.commit()
    events.emit("queue.changed")
    if client is not None and not on:
        tick(c, client)
    return on


def _top(c) -> float:
    """The place ahead of every job, and of those still being added at the top (app/orders)."""
    r = c.execute(f"SELECT MIN(p) FROM (SELECT MIN(position) p FROM queue WHERE state IN {sql_in(ACTIVE)} UNION ALL SELECT MIN(place) FROM orders)").fetchone()[0]
    return (r if r is not None else 1.0) - 1.0


def _behind(c, pid: str) -> float | None:
    """The place right behind a waiting job (ahead of the one that follows it); None when it no longer waits."""
    r = c.execute(f"SELECT position FROM queue WHERE id = ? AND state = '{JOB.WAITING}'", (pid,)).fetchone()
    if not r:
        return None
    nxt = c.execute(f"SELECT MIN(position) FROM queue WHERE state = '{JOB.WAITING}' AND position > ?", (r[0],)).fetchone()[0]
    return (r[0] + nxt) / 2 if nxt is not None else r[0] + 1.0


def _bottom(c) -> float:
    r = c.execute(f"SELECT MAX(position) FROM queue WHERE state IN {sql_in(ACTIVE)}").fetchone()[0]
    return (r if r is not None else 0.0) + 1.0


TEXT_ONLY = "Prompt helper"  # the source of jobs that make text, no image (app/prompting): no card in the gallery
PREVIEW = "Preview"          # the source of jobs that show something in a window and keep nothing (who a point picks): no card
PIECE = "Piece of a video"   # the source of jobs that make one piece of a long video (app/segments): no card, the joined video is what arrives
MAKES_CARD = f"coalesce(source, '') NOT IN ('{TEXT_ONLY}', '{PREVIEW}', '{PIECE}')"
WAITED_FOR = f"coalesce(source, '') IN ('{TEXT_ONLY}', '{PREVIEW}')"  # a queue row's condition: somebody waits for it at a window (it runs though the queue is paused)  # a queue row's condition: its job gets a card while it waits and runs


def mark(node_id) -> str:
    """A node's id as it is in the names of the files it saves."""
    return re.sub(r"[^0-9A-Za-z]+", "-", str(node_id))


def in_space(graph: dict, slug: str, job: str = "") -> dict:
    """The job's files saved under the space's own folder of the staging folder (.staging/<slug>/...), so the
    watcher files them into that space. Each node that saves files names them after itself and the job
    (cs-<its id>~<the job's first 8 characters>): where files go is ComfyShelf's to decide, a file says which output
    node made it (arrival.sent_with), and two engines saving at the same moment never choose the same name. A Keep as
    artifact node's files wait apart, in the space's .artifacts/ (artifacts.py), never filed as images."""
    from . import artifacts
    token = f"~{job[:8]}" if job else ""
    out = {}
    for k, n in graph.items():
        if isinstance(n, dict) and "filename_prefix" in (n.get("inputs") or {}):  # a text, or a link to another node's: ours either way
            kept = n.get("class_type") == artifacts.NODE and job
            n = {**n, "inputs": {**n["inputs"], "filename_prefix": artifacts.prefix(slug, mark(k), job) if kept else f"{slug}/cs-{mark(k)}{token}"}}
        out[k] = n
    return out


def image_of(c, row, graph: dict | None = None) -> int | None:
    """A job's image, as the id of its card. While the job runs that is its row in the gallery (placeholders.py),
    which becomes the image when the file arrives, id kept; while it waits, the card it has when the waiting jobs
    are read (waiting.py: a negative id); for a finished job, the image (the first, when it made several). None: no
    image (it failed, was cancelled, or made none)."""
    from . import placeholders, waiting, workflow
    r = c.execute("SELECT id FROM images WHERE sha256 = ?", (placeholders.sha_of(row["id"]),)).fetchone()
    # arrived: the file's own name now, the card's id kept, before the job is marked done (images.job, indexed)
    r = r or c.execute(f"SELECT id FROM images WHERE job = ? AND missing = {IMG.PRESENT} ORDER BY id LIMIT 1", (row["id"],)).fetchone()
    if r:
        return r[0]
    if row["state"] == JOB.WAITING:
        # its card is read from what was kept of the job (waiting.py): read now if the background has not got to it,
        # so the card asked for next is there; a job with no card (it makes no image) has none
        from . import queue
        queue.describe(c, None, [row["id"]])
        has = c.execute("SELECT 1 FROM job_info WHERE id = ? AND as_image IS NOT NULL", (row["id"],)).fetchone()
        return waiting.card_id(c, row["id"]) if has else None
    if row["state"] != JOB.DONE:
        return None
    sig = workflow.signature(graph if graph is not None else json.loads(row["graph"]))
    r = c.execute(f"SELECT id FROM images WHERE gen_sig = ? AND profile = ? AND missing = {IMG.PRESENT} ORDER BY id LIMIT 1", (sig, row["profile"])).fetchone()
    return r[0] if r else None


SLICE, BREATH = 0.4, 0.05  # seconds many jobs are written for in one go, and what others then have (SQLite looks again for its turn within a tenth of a second)
_many = threading.local()  # .jobs: inside batch(), the jobs added so far (profile, id): said once, at its end


@contextlib.contextmanager
def batch(c):
    """Many jobs queued as one change (a New task of hundreds): few writes to the database and one word to the pages,
    in place of one each. Everything the caller writes for the jobs belongs inside, too: the queue's lock is taken
    first. A thread that wrote first and asked for the lock after would wait for a tick that holds the lock and waits
    to write: each stuck on the other until the database gave up, half a minute later.

    Gives a function to call after each job, once all that belongs with it is written: every SLICE seconds it saves
    what there is and lets others have their turn. The database has one writer at a time, and thousands of jobs held
    in one write kept everything else that saves (a delete, stars, the queue's worker) waiting to the end.
    Nothing slow belongs inside: no engine is asked, no large file read."""
    if getattr(_many, "jobs", None) is not None:  # inside another: that one says when, and ends it
        yield lambda: None
        return
    saved = 0  # how many of the jobs are in the database for good
    since = 0.0

    def breathe() -> None:
        nonlocal saved, since
        if time.monotonic() - since < SLICE:
            return
        c.commit()
        saved = len(_many.jobs)
        _lock.release()
        try:
            time.sleep(BREATH)
        finally:
            _lock.acquire()
        since = time.monotonic()

    _many.jobs = []
    try:
        with _lock:
            since = time.monotonic()
            yield breathe
            c.commit()
            saved = len(_many.jobs)
    finally:
        jobs, _many.jobs = _many.jobs[:saved], None  # (it failed halfway: those saved before are in the queue, and said)
        by: dict[int, list[str]] = {}
        for profile, pid in jobs:
            by.setdefault(profile, []).append(pid)
        for profile, ids in by.items():
            events.emit("job.queued", profile, ids=ids)


class Line:
    """Where the jobs of one piece of work go, and which they were (laid)."""

    def __init__(self, place: float | None, step: float):
        self.place, self.step, self.ids = place, step, []

    def next(self) -> float | None:
        at = self.place
        if at is not None:
            self.place = at + self.step
        return at


@contextlib.contextmanager
def laid(place: float | None = None, step: float = 0.0):
    """The jobs added inside go one after another from this place (None: where add() puts them); the Line says which."""
    out = getattr(_many, "line", None)
    if out is not None:  # inside another, whose places these jobs take
        yield out
        return
    _many.line = line = Line(place, step)
    try:
        yield line
    finally:
        _many.line = None


def room_at_top(c, n: int) -> tuple[float, float]:
    """Places at the top of the line for this many jobs that are still to come: (the first, the step to the next). For
    a user who is not root, the top is ahead of their own jobs only."""
    from . import users
    w = users.current()
    with _lock:
        if w and not w.root:
            r = c.execute(f"SELECT MIN(position) FROM queue WHERE user = ? AND state = '{JOB.WAITING}'", (w.user["id"],)).fetchone()[0]
            if r is None:
                return _bottom(c), 1.0
            prev = c.execute(f"SELECT MAX(position) FROM queue WHERE state = '{JOB.WAITING}' AND position < ?", (r,)).fetchone()[0]
            if prev is not None:
                step = (r - prev) / (n + 1)
                return prev + step, step
            return r - n, 1.0
        return _top(c) - n + 1, 1.0


def add(c, graph: dict, workflow: dict | None = None, extra: dict | None = None, front: bool = False, source: str = "ComfyShelf",
        after: str | None = None, also: Callable[[str], None] | None = None, inputs: list[tuple[str, str]] | None = None,
        lane: str | None = None, task: str | None = None) -> str:
    """Queue a job: at the end, or at the front (ahead of every waiting job; not the running one), or right after
    another job (the next of a batch sent to the front: the batch stays in its order). Its id.
    The job belongs to the request's user and space (users.py): its images go there.
    also: writes that belong with the job (what was sent, in submissions), given its id and made in the same
    transaction, so no tick can hand the engine a job whose submission isn't written yet.
    inputs: the pictures the job needs, (path here, name in the engine's input folder): handed to the engine that
    runs it when it is (hand_in), not now. Queueing is a put: it never waits on an engine.
    lane: side for a quick job the side engines take while they run (side.py); None: the cards'.
    task: what the job does, as the Queue names it (Extend, Redraw, Enhance · Face, Image to video); None: where it
    came from, when that is not ComfyShelf itself (an import, the prompt helper)."""
    from . import users
    w = users.current()
    if w and not w.can_add:
        raise PermissionError(f"This space belongs to {w.profile['name']}. Jobs cannot be queued in it.")
    if w and w.guest:  # the guest's limits (settings): jobs waiting at once, jobs per day
        from . import prefs
        g = prefs.now().access.guest
        waiting = c.execute(f"SELECT COUNT(*) FROM queue WHERE user = ? AND state IN {sql_in(ACTIVE)}", (w.user["id"],)).fetchone()[0]
        today = c.execute("SELECT COUNT(*) FROM queue WHERE user = ? AND created_at > ?", (w.user["id"], time.time() - 86400)).fetchone()[0]
        if waiting >= g.max_waiting:
            raise PermissionError(f"The guest can have {g.max_waiting} jobs waiting. Wait for a job to finish.")
        if today >= g.max_per_day:
            raise PermissionError(f"The guest can queue {g.max_per_day} jobs a day. Today's limit is reached.")
    at = None  # a place in line worked out here (a user's own front)
    if w and not w.root and (front or after):  # the order is root's: a user's "at the top" is ahead of their own jobs only
        mine = after and c.execute("SELECT 1 FROM queue WHERE id = ? AND user = ?", (after, w.user["id"])).fetchone()
        after = after if mine else None
        if front and not after:
            r = c.execute(f"SELECT MIN(position) FROM queue WHERE user = ? AND state = '{JOB.WAITING}'", (w.user["id"],)).fetchone()[0]
            if r is None:
                front = False  # none waiting: at the end, as everyone's
            else:
                prev = c.execute(f"SELECT MAX(position) FROM queue WHERE state = '{JOB.WAITING}' AND position < ?", (r,)).fetchone()[0]
                front, at = False, (r - 1.0 if prev is None else (prev + r) / 2)
    pid = str(uuid.uuid4())
    line = getattr(_many, "line", None)
    if line is not None:
        given = line.next()
        at = at if given is None else given
        line.ids.append(pid)
    ex = dict(extra or {})
    if workflow is not None:  # beside what the extra carries already (made.py's description)
        ex["extra_pnginfo"] = {**(ex.get("extra_pnginfo") or {}), "workflow": workflow}
    profile, user = (w.profile["id"], w.user["id"]) if w else (users.ROOT_PROFILE, None)
    graph = in_space(graph, w.profile["slug"] if w else users.own_slug(users.ROOT), pid)
    from . import prompting
    graph = prompting.fill(c, profile, graph)  # a language model in it told what the prompt helper learned, if it asks
    if getattr(_many, "jobs", None) is None and c.in_transaction:
        c.commit()  # what the caller wrote for this job is kept now: nothing written is held while waiting for the lock (see batch)
    with _lock:
        c.execute("INSERT INTO queue (id, position, state, graph, extra, created_at, source, profile, user, inputs, lane, task) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                  (pid, (_behind(c, after) if after else None) or (_top(c) if front else at if at is not None else _bottom(c)), JOB.WAITING, json.dumps(graph), json.dumps(ex),
                   time.time(), source, profile, user, json.dumps([list(x) for x in inputs]) if inputs else None, lane,
                   task or (source if source != "ComfyShelf" else None)))
        if also:
            also(pid)
        if getattr(_many, "jobs", None) is not None:  # one of a batch: written and said with the rest
            _many.jobs.append((profile, pid))
            return pid
        c.commit()
    events.emit("job.queued", profile, ids=[pid])
    return pid


def hand_in(c, job, client: comfy.Client) -> None:
    """The files a job needs (pictures, videos), put into the input folder of the engine about to run it (its loader
    nodes name them). One already there is left as it is (the name says what it holds: shelf-<its hash>). One that
    moved within the library since the job was queued is taken from where it is now. One gone from the library fails
    the job, saying which."""
    from . import engine_files, input_folder
    try:
        input_folder.put_back(c, json.loads(job["graph"] or "{}"), client)  # removed after an earlier job: back from its source
    except (KeyError, IndexError, ValueError, OSError):
        pass
    try:
        wanted = json.loads(job["inputs"] or "[]")
    except (KeyError, IndexError, ValueError):
        return
    if not wanted:
        return
    own = client._own("input")
    for path, name in wanted:
        if own and (own / name).is_file():
            continue
        p = Path(path)
        if not p.is_file():
            # moved since the job was queued: another job made of the same video finished first, and the video is
            # now the earlier version of what that one made. It is the same file, found by what it holds
            from . import generate
            p = Path(generate.library_file(c, name, job["profile"]) or path)
        try:
            engine_files.record(c, "input", [client.upload_image(p, name)], job["profile"], source=str(p))
            c.commit()  # never held while the next picture is sent: other engines' hand-overs write too
        except OSError as e:
            if not p.is_file():  # gone from the library (deleted, moved, its drive not there)
                raise comfy.ComfyError(f"The file {p.name} is gone from the library. Rescan the library, then queue the job again.") from None
            # the picture is there: it is the engine's input folder that could not be written (full, not allowed)
            raise comfy.ComfyError(f"The file {p.name} could not be copied into the engine's input folder. {e.strerror or e}.") from None


def _rows(c, states: tuple[str, ...]) -> list[dict]:
    q = ",".join("?" * len(states))
    return [dict(r) for r in c.execute(f"SELECT * FROM queue WHERE state IN ({q}) ORDER BY position, created_at", states).fetchall()]


def waiting(c) -> list[dict]:
    """Every waiting job, whole (its graph too), in line order. For what needs them all; see the three below."""
    return _rows(c, (JOB.WAITING,))


LIGHT = "id, position, state, source, created_at, started_at, finished_at, error, profile, user, engine, pin, why, retried, care"  # a job without its workflow


def listed(c, states: tuple[str, ...], profile: int | None = None, limit: int | None = None) -> list[dict]:
    """Jobs as a list shows them, without their graphs and workflows (megabytes, for a long queue of canvas jobs):
    waiting and running in line order, finished ones newest first."""
    ended = states[0] not in ACTIVE
    w = "" if profile is None else f" AND profile = {int(profile)}"
    order = "finished_at DESC" if ended else "position, created_at"
    sql = f"SELECT {LIGHT} FROM queue WHERE state IN ({','.join('?' * len(states))}){w} ORDER BY {order}" + (f" LIMIT {int(limit)}" if limit else "")
    return [dict(r) for r in c.execute(sql, states)]


def next_waiting(c) -> dict | None:
    """The first in line, alone."""
    r = c.execute(f"SELECT * FROM queue WHERE state = '{JOB.WAITING}' ORDER BY position, created_at LIMIT 1").fetchone()
    return dict(r) if r else None


def count_waiting(c) -> int:
    return c.execute(f"SELECT COUNT(*) FROM queue WHERE state = '{JOB.WAITING}'").fetchone()[0]


def waiting_ids(c) -> list[str]:
    return [r[0] for r in c.execute(f"SELECT id FROM queue WHERE state = '{JOB.WAITING}' ORDER BY position, created_at")]


def busy(c) -> bool:
    """Is any job waiting or running?"""
    return c.execute(f"SELECT EXISTS (SELECT 1 FROM queue WHERE state IN {sql_in(ACTIVE)})").fetchone()[0] == 1


def running_jobs(c) -> list[dict]:
    """The jobs the engines are running: one for each engine at most, in their order in line (the engines are
    handed their jobs at the same time: which one the engine started a moment sooner says nothing)."""
    return _rows(c, (JOB.RUNNING,))


def running(c) -> dict | None:
    """The job running (with several engines: the one first in line). For what shows or asks about one."""
    r = running_jobs(c)
    return r[0] if r else None


def finished(c, limit: int = 100, profile: int | None = None) -> list[dict]:
    w = "" if profile is None else f" AND profile = {int(profile)}"
    return [dict(r) for r in c.execute(f"SELECT * FROM queue WHERE state IN {sql_in(ENDED)}{w} ORDER BY finished_at DESC LIMIT ?", (limit,)).fetchall()]


def graph_of(c, pid: str) -> dict | None:
    r = c.execute("SELECT graph FROM queue WHERE id=?", (pid,)).fetchone()
    return json.loads(r[0]) if r else None


def workflow_of(c, pid: str) -> dict | None:
    r = c.execute("SELECT extra FROM queue WHERE id=?", (pid,)).fetchone()
    return (json.loads(r[0]).get("extra_pnginfo") or {}).get("workflow") if r else None


IDLE = "notify.idle_at"  # when the queue was last empty (settings table): what ran since is what queue.empty counts


done_count = 0  # jobs that ended well since the server started: whoever looks for their images compares it with what it saw last


stopping: dict[str, float] = {}  # running jobs that were cancelled, and when: their engines have been told
_told: dict[str, float] = {}  # those jobs -> when their engine was last told to stop (told again while they run: tick)
TELL_AGAIN = 10  # seconds

CANCEL_PATIENCE = 120  # seconds an engine has to stop a cancelled job, when it says nothing meanwhile
STALLED = "Its engine stopped working on it: no step, no preview and no log line for {minutes} minutes. The job went back in line {times} times and stalled each time."
STUCK = "The engine stopped working on a job and did not answer when told to stop. ComfyShelf is restarting it. If it stays like this, the card's driver has failed: restart the machine."
STUCK_AGAIN = "The engine stopped working on a job again, right after it was restarted. The card's driver has most likely failed: restart the machine. The card gets no jobs until its engine is started by hand."
ON_TRIAL = 10  # minutes of silence allowed to the first job of an engine that was just restarted for being stuck
LOST_AT_MOST = 2  # times a job goes back in line after its engine restarted under it; once more, and it has failed
_lost: dict[str, int] = {}  # job -> how often its engine restarted while running it (since this server started)
_lost_ram: dict[str, tuple[int, int, str | None]] = {}  # job -> the most memory its engine, and the other engines together, were seen to hold then, and its node then


def _finish(c, pid: str, state: str, error: str | None = None, where: str | None = None) -> None:
    """A job ended: saved (committed), then said (job.ended; queue.empty, per space, when nothing is left). where:
    what the engine said beside a failure's message (_where_it_failed): kept with the job under its message, whose
    first line is what lists and notices show."""
    now = time.time()
    r = c.execute("SELECT profile FROM queue WHERE id=?", (pid,)).fetchone()
    c.execute("UPDATE queue SET state=?, error=?, finished_at=? WHERE id=?", (state, f"{error}\n{where}" if error and where else error, now, pid))
    if state in (JOB.DONE, JOB.FAILED) and r:  # what the run made, for when the queue runs empty (_emptied)
        c.execute("""INSERT INTO run_counts (profile, done, failed) VALUES (?, ?, ?) ON CONFLICT(profile) DO UPDATE SET
                      done = done + excluded.done, failed = failed + excluded.failed""", (r["profile"], int(state == JOB.DONE), int(state == JOB.FAILED)))
    _record(c, [pid], state, error)
    if state != JOB.DONE:  # no image will come: what the job was given goes (one refused before it ran has no row to take it)
        from . import jobvalues
        if state == JOB.FAILED:  # kept beside the failed job, not among the gallery's values: queued again, it is the job it was (failed.py)
            c.execute("UPDATE queue SET given = ? WHERE id = ?", (jobvalues.taken(c, pid), pid))
        jobvalues.forget(c, [pid])
    _trim(c)
    c.commit()
    if state == JOB.DONE:
        global done_count
        done_count += 1
    events.emit("job.ended", r["profile"] if r else None, id=pid, state=state, error=error)
    if not busy(c):
        _emptied(c)


def _record(c, ids: list[str], state: str, error: str | None = None) -> None:
    """How these jobs ended, written where what was sent is remembered (submissions), in the same change as the
    queue's own: a job has one state, never two that a later look has to bring together."""
    status, why = ("done", None) if state == JOB.DONE else ("error", error or state)
    for i in range(0, len(ids), 900):
        chunk = ids[i:i + 900]
        c.execute(f"UPDATE submissions SET status=?, error=? WHERE status='queued' AND prompt_id IN ({','.join('?' * len(chunk))})", [status, why, *chunk])


def _trim(c) -> None:
    """Only the last finished jobs are kept. What a run made is counted beside (run_counts), not from these rows: a
    queue that never runs empty kept every job that ever ended, and each job's end read them all."""
    # failed jobs are not among them: kept until seen to (failed.py), as many as its setting says
    from . import failed
    passing = f"state IN {sql_in(ENDED)} AND NOT ({failed.KEPT})"
    old = f"{passing} AND id NOT IN (SELECT id FROM queue WHERE {passing} ORDER BY finished_at DESC LIMIT ?)"
    args = (KEEP_FINISHED,)
    # what was read of them goes with them: job_info holds jobs the queue holds (queue._whole sums it on its own)
    c.execute(f"DELETE FROM job_info WHERE id IN (SELECT id FROM queue WHERE {old})", args)
    c.execute(f"DELETE FROM queue WHERE {old}", args)
    failed.trim(c)
    # how long jobs took: the estimates read the newest 2000 (queue.Estimator), so older ones only take room
    c.execute("DELETE FROM durations WHERE finished < (SELECT finished FROM durations ORDER BY finished DESC LIMIT 1 OFFSET 5000)")


def _cancel_waiting(c, ids: list[str] | None) -> list:
    """These waiting jobs (None: every one) cancelled together: one change, said once each, the queue's end noticed
    once. A job that is no longer waiting (it ran, it ended) is left as it is. The rows cancelled."""
    gone: list = []
    if ids is None:
        gone = c.execute(f"SELECT id, profile, rowid AS card FROM queue WHERE state = '{JOB.WAITING}'").fetchall()
        c.execute(f"UPDATE queue SET state = '{JOB.CANCELLED}', error='cancelled', finished_at=? WHERE state = '{JOB.WAITING}'", (time.time(),))
    for i in range(0, len(ids or []), 900):
        chunk = ids[i:i + 900]
        q = ",".join("?" * len(chunk))
        gone += c.execute(f"SELECT id, profile, rowid AS card FROM queue WHERE state = '{JOB.WAITING}' AND id IN ({q})", chunk).fetchall()
        c.execute(f"UPDATE queue SET state = '{JOB.CANCELLED}', error='cancelled', finished_at=? WHERE state = '{JOB.WAITING}' AND id IN ({q})", [time.time(), *chunk])
    _record(c, [r["id"] for r in gone], JOB.CANCELLED, "cancelled")
    from . import jobvalues
    jobvalues.forget(c, [r["id"] for r in gone])
    _trim(c)
    c.commit()
    for r in gone:
        events.emit("job.ended", r["profile"], id=r["id"], state=JOB.CANCELLED, error="cancelled", card=-r["card"])  # card: its id as a card (waiting.py)
    if gone and not busy(c):
        _emptied(c)
    return gone


def _emptied(c) -> None:
    """The queue ran empty: what each space had done and failed since it was last empty (queue.empty)."""
    db.set_setting(c, IDLE, time.time())
    per = {r["profile"]: {JOB.DONE: r["done"], JOB.FAILED: r["failed"]} for r in c.execute("SELECT profile, done, failed FROM run_counts")}
    c.execute("DELETE FROM run_counts")
    c.commit()
    for profile, n in per.items():
        events.emit("queue.empty", profile, **n)


def _where_it_failed(m: dict) -> str:
    """What the engine says beside an error's message: the node that raised it, the kind of error, and where in
    the code (the traceback). What tells one cause from another when the message alone says "Invalid argument"."""
    node = " ".join(str(x) for x in (m.get("node_type"), f"(node {m['node_id']})" if m.get("node_id") is not None else None) if x)
    trace = m.get("traceback")
    trace = "".join(trace) if isinstance(trace, list) else trace if isinstance(trace, str) else ""
    return "\n".join(x for x in (f"Node: {node}" if node else "", str(m.get("exception_type") or ""), trace.strip()) if x)


# how a job ends that would otherwise leave no trace: done with nothing in the gallery, or gone from the engine
NO_FILE = "The engine finished this job but saved no file."
UNASKED = "The engine stopped this job before it finished. Nobody cancelled the job in ComfyShelf."


def _saving_nodes(graph: dict) -> set[str]:
    """The nodes of a job's workflow (API form) that save its files: those with a file name prefix (Save Image, Save
    Video...), but Keep as artifact, whose pictures are not the job's result."""
    from . import artifacts
    return {str(k) for k, n in (graph or {}).items() if isinstance(n, dict) and "filename_prefix" in (n.get("inputs") or {})
            and n.get("class_type") != artifacts.NODE}


def _saved_by(outputs: dict, nodes: set[str]) -> bool:
    """Whether any of these nodes saved a file, as the engine says of a job's outputs ({node: {"images": [{filename,
    subfolder, type}]}}: pictures, videos and sound alike)."""
    return any(isinstance(x, dict) and x.get("filename") and x.get("type", "output") == "output"
               for k, out in (outputs or {}).items() if str(k) in nodes and isinstance(out, dict)
               for v in out.values() if isinstance(v, list) for x in v)


def _ended(client: comfy.Client, pid: str) -> tuple[str, str | None, str | None] | tuple[str, str | None] | None:
    """(state, error, where it failed) once the engine's history has the job; None while it hasn't. The error is the
    engine's message, which everything that reads it goes by; where it failed is kept with the job beside it. A job
    whose workflow saves files and that saved none failed, saying so: done, it left nothing anywhere (NO_FILE)."""
    h = client.history(pid)
    if h is None:
        return None
    st = h.get("status") or {}
    if st.get("status_str") == "error":
        msgs = [m[1].get("exception_message") for m in st.get("messages", []) if isinstance(m, list) and len(m) > 1 and isinstance(m[1], dict)]
        interrupted = any(isinstance(m, list) and m and m[0] == "execution_interrupted" for m in st.get("messages", []))
        if interrupted:
            return JOB.CANCELLED, "cancelled"
        where = "\n\n".join(w for m in st.get("messages", []) if isinstance(m, list) and len(m) > 1 and isinstance(m[1], dict) and m[1].get("exception_message")
                            for w in [_where_it_failed(m[1])] if w)
        return JOB.FAILED, engines.plain("; ".join(x.strip() for x in msgs if x) or "failed"), where or None
    prompt = h.get("prompt")
    saving = _saving_nodes(prompt[2] if isinstance(prompt, list) and len(prompt) > 2 and isinstance(prompt[2], dict) else {})
    if saving:
        outputs = h.get("outputs") or {}
        if not _saved_by(outputs, saving):  # what the live connection saw of it, for an engine whose history says less
            from . import context
            run = context.monitor.run(pid) if getattr(context, "monitor", None) else None
            if not _saved_by((run or {}).get("outputs") or {}, saving):
                return JOB.FAILED, NO_FILE
    return JOB.DONE, None


_taking: dict[str, str] = {}  # jobs being handed to an engine now, and to which (under _lock): no other engine picks them
                              # meanwhile, and that engine counts as at work with that job's models
_ticking = threading.Lock()  # one tick at a time; a tick asked for while one runs is that one


def _handed(c, row) -> dict:
    """What goes to the engine beside a job's graph: its canvas workflow, and what its files say they were made to
    have (attributes/creation.py: in_file), as it is now, not as it was when the job was queued."""
    from .attributes import creation
    ex = json.loads(row["extra"] or "{}")
    said = creation.in_file(c, row)
    info = dict(ex.get("extra_pnginfo") or {})
    ours = {k: v for k, v in (info.pop("comfyshelf", None) or {}).items() if k != "labels"}  # what the job carries of ours (made.py), kept
    if said:
        ours["labels"] = said
    if ours:
        info["comfyshelf"] = ours
    if info:
        ex["extra_pnginfo"] = info
    else:
        ex.pop("extra_pnginfo", None)
    share = _video_release()
    from . import converting
    if share and converting.kind_of(json.loads(row["graph"]))[-1] == "v":  # a video job: spent models are let go as it runs (comfyshelf_live/release.py)
        ex["comfyshelf_ram_headroom"] = share / 100
    return ex


def _video_release() -> int:
    """Root's setting: below what share of free memory a video job's engine lets go of what it no longer needs (0: off)."""
    from . import prefs
    return int(getattr(prefs.now().comfy.cards, "video_release", 0) or 0)


def tick(c, client) -> None:
    """For each engine: settle its running job if the engine finished it (or lost it: a restart puts it back first
    in line), then hand it the next one when it runs nothing and the queue isn't paused. client: the engines, or one
    engine's client. Called every half second by the queue's worker (background/queue.py), and by what wants the next
    job handed over at once (a new job, a resume). Reading the queue never calls it.

    An engine is asked without holding the queue's lock (_lock): an engine that takes connections and never
    answers holds up this tick, not a New task, a cancel or the Queue tab. What the answers lead to is written
    under the lock, after checking the job is still where it was."""
    if not _ticking.acquire(blocking=False):
        return
    try:
        all_ = engines.some(client)
        every = all_.shared
        if every is not None:  # a machine with several cards: one job may have them all (speed.py)
            from . import speed
            speed.keep(all_)
            _tick(c, every, all_, settle_only=True)
            with _lock:
                run = _running_on(c, every, all_)
                if run and every.silent_since and every.silent() > engines.SILENT_SECONDS:  # that engine went away: its job is any card's again
                    c.execute(f"UPDATE queue SET state = '{JOB.WAITING}', position=?, engine=NULL, why=NULL, started_at=NULL WHERE id=?", (_top(c), run["id"]))
                    c.commit()
                    speed.failed("the engine for every card stopped answering")
                    run = None
            if run is None and not speed.take(c, all_):
                every = None  # no job has every card: each card's engine goes on with its own
        # each engine's job settled and its next one picked in turn (each pick knows the ones before it), then every
        # hand-over at the same time: one engine's (its pictures sent, an engine slow to answer) never holds up another's
        rounds = [(eng, None) for eng in all_] if every is None else []
        if all_.side:  # the side engines: their lane's jobs (side.py)
            from . import side
            side.keep(c, all_)
            side.look(all_)
            on = side.on(all_)
            rounds += [(eng, side.LANE) for eng in on]
            # a side engine no longer meant to run (stopped, or fewer wanted) is never asked again: its job back in line
            off = [e.id for e in all_.side if e not in on]
            if off:
                with _lock:
                    stuck = [r[0] for r in c.execute(f"SELECT engine FROM queue WHERE state = '{JOB.RUNNING}' AND engine IN ({','.join('?' * len(off))})", off)]
                for eid in stuck:
                    release(c, eid)
        hands = [h for eng, lane in rounds if (h := _tick(c, eng, all_, lane=lane))]
        _waits_said(c, all_)
        if c.in_transaction:  # nothing of this round left open: the hand-overs write on connections of their own
            c.commit()
        _each(hands)
        from . import placeholders
        with _lock:
            placeholders.sync(c)  # the running jobs' rows in the gallery
    finally:
        _ticking.release()


_pool = ThreadPoolExecutor(max_workers=32, thread_name_prefix="queue-engine")


def _each(hands: list[Callable[[], None]]) -> None:
    """The hand-overs at once, each on a thread of its own (with its own connection); returns when all are done.
    One alone runs here."""
    if len(hands) == 1:
        hands[0]()
        return
    def run(h):
        try:
            db.owned(h)()
        finally:
            db.release()  # a pool's thread keeps no connection between rounds
    for f in [_pool.submit(run, h) for h in hands]:
        try:
            f.result()
        except Exception:  # noqa: BLE001 - one engine's failed round spoils nothing for the others (logged by the worker)
            import logging
            logging.getLogger(__name__).exception("queue round")


def _policy() -> dispatch.Policy:
    """How a free engine picks its job: root's settings."""
    try:
        from . import prefs
        p = prefs.now().comfy.cards
        return dispatch.Policy(window=p.window, affinity=p.affinity, max_skips=p.max_skips, fit=p.fit)
    except Exception:  # noqa: BLE001 - no settings (a test's bare database)
        return dispatch.Policy()


_loads: dict[str, frozenset[str]] = {}  # a job's models, worked out once: a job's graph is not changed after it is queued


def _models(c, pid: str) -> frozenset[str]:
    """The model files a job loads (dispatch.models_of), kept for the jobs near the front of the line."""
    if pid not in _loads:
        r = c.execute("SELECT graph FROM queue WHERE id = ?", (pid,)).fetchone()
        _loads[pid] = dispatch.models_of(json.loads(r["graph"])) if r else frozenset()
        for k in list(_loads)[:-2000]:
            _loads.pop(k)
    return _loads[pid]


def _holds(c, eng: engines.Engine) -> frozenset[str]:
    """The models an engine has loaded: those of the last job it took (after a restart of ComfyShelf: read from the queue)."""
    if eng.models is None:
        r = c.execute("SELECT id FROM queue WHERE engine = ? AND started_at IS NOT NULL ORDER BY started_at DESC LIMIT 1", (eng.id,)).fetchone()
        eng.models = _models(c, r["id"]) if r else frozenset()
    return eng.models


MODEL_FOLDERS = ("checkpoints", "diffusion_models", "unet", "vae", "text_encoders", "clip")
_sizes: dict[str, int | None] = {}


def _file(models_dir, name: str):
    """A model file where the engine reads it (None: not found here, as with an engine on another machine). A file
    not found is looked for again the next time: it may have been downloaded since."""
    if not models_dir:
        return None
    if name not in _files:
        from . import folders
        bases = [models_dir, *(f.path for f in folders.every() if f.slot != 1 and f.reachable())]  # mains first, as the engine
        found = next((p for p in (b / f / name for b in bases for f in MODEL_FOLDERS) if p.is_file()), None)
        if found is None:
            return None
        _files[name] = found
    return _files[name]


_files: dict = {}


def _key(models: frozenset[str]) -> str:
    return measures.key(models)


_sizes: dict[str, int | None] = {}  # a job's size class (measures.size_class), worked out once


def _size(c, pid: str) -> int | None:
    if pid not in _sizes:
        r = c.execute("SELECT graph FROM queue WHERE id = ?", (pid,)).fetchone()
        _sizes[pid] = measures.size_class(json.loads(r["graph"] or "{}")) if r else None
        for k in list(_sizes)[:-2000]:
            _sizes.pop(k)
    return _sizes[pid]


_cards: dict[str, int | None] = {}  # a job's estimate, worked out once: neither its graph nor its files change while it waits


def _measured(c, models: frozenset[str], what: str, cls: int | None = None) -> int | None:
    """What these models were seen to take for a job of this size class (measures.py): of a card's memory (peak), or of
    the machine's (ram). None: not seen yet."""
    return measures.measured(c, models, what, cls)


def _worked_out(c, models: frozenset[str], graph: dict, models_dir) -> int | None:
    """The card memory a workflow takes, from what it makes and its files (card.estimate). None: a file is not found."""
    from . import card, traits
    files = {m: _file(models_dir, m) for m in models}
    if any(f is None for f in files.values()):
        return None
    book = traits.Book(c)
    return card.estimate({f: book.family(m)[0] or None for m, f in files.items()}, graph)


def needs_of(c, models: frozenset[str], graph: dict, models_dir) -> tuple[int | None, int | None]:
    """(the card memory, the machine's memory) a workflow not queued yet takes: measured, else worked out."""
    cls = measures.size_class(graph)
    return (_measured(c, models, "peak", cls) or _worked_out(c, models, graph, models_dir), _ram_of(c, models, models_dir, cls))


def _need(c, pid: str, models_dir) -> int | None:
    """The card memory a job takes: the most its models were seen to take (needs), else worked out from its workflow
    and its files (card.estimate); None when neither is known."""
    models = _models(c, pid)
    if not models:
        return None
    if seen := _measured(c, models, "peak", _size(c, pid)):
        return seen
    if pid not in _cards:
        g = c.execute("SELECT graph FROM queue WHERE id = ?", (pid,)).fetchone()
        size = _worked_out(c, models, json.loads(g["graph"] or "{}") if g else {}, models_dir)
        if size is None:
            return None  # a file not found here: looked for again the next time
        _cards[pid] = size
        for k in list(_cards)[:-2000]:
            _cards.pop(k)
    return _cards[pid]


def _seen(c, pid: str, ram: int, ran=None) -> None:
    """The machine's memory an engine's process held while running this job (the most seen), kept for the job's
    models. Also for a job whose engine was stopped under it: killed for memory, what it held just before is the
    least such a job takes, and the only time it is ever seen."""
    measures.seen(c, _models(c, pid), _size(c, pid), ram)
    steps.kept_for(c, pid, _models(c, pid), _size(c, pid), ran)  # and where in the job it held it


def _learn(c, s: dict | None, pid: str, ram_seen: int = 0, ran=None) -> None:
    """A job ended well: the most memory it took on the card (s: what the engine said after it, asked before the
    queue's lock is taken), kept for its models. ram_seen: the most of the machine's memory seen held meanwhile."""
    peak, models = ((s or {}).get("card") or {}).get("peak"), _models(c, pid)
    if peak and models:
        measures.learned(c, models, _size(c, pid), peak)
    # and of the machine's memory: what the engine's process holds with them loaded, or held at most meanwhile, as the
    # engine itself saw it (ram_most: also for a job this server did not watch from its start, after a restart)
    ram = [x for x in ((s or {}).get("ram"), ((s or {}).get("ram_most") or {}).get("ram")) if isinstance(x, int)]
    _seen(c, pid, max([*ram, ram_seen]), (s or {}).get("steps") or ran)


def _to_come(c, e, pid: str, where, now: float) -> int | None:
    """What the job an engine runs, or was just handed, will hold at most from here on: other jobs leave it that
    room. From its steps where the last such job's are kept (steps.py): a job that takes the most at its end is kept
    room for until then, and one past that step for nothing. Not known: what the whole job takes, while it may still
    be reading its models in. After that the machine's free memory shows them."""
    known = steps.to_come(c, pid, _models(c, pid), _size(c, pid), e.job_node, e.job_steps) if e.job_node is not None else None
    if known is not None:
        return known
    return _ram(c, pid, where) if e.loading_until > now else None


def _ram_of(c, models: frozenset[str], models_dir, cls: int | None = None) -> int | None:
    from . import ram
    return _measured(c, models, "ram", cls) or (ram.estimate([_file(models_dir, m) for m in sorted(models)]) if models_dir else None)


def _ram(c, pid: str, models_dir=None) -> int | None:
    """What an engine's process holds of the machine's memory while running this job: as measured for its models
    (_seen), else worked out from its model files (ram.estimate). None: neither is known."""
    models = _models(c, pid)
    return _ram_of(c, models, models_dir, _size(c, pid)) if models else None


def _with_care(c, run: dict, eng: engines.Engine, all_: engines.Engines) -> tuple[str, str | None] | None:
    """A job ran out of memory on this card: what it is tried again with (care.py), and the card it is kept for then.
    None: nothing would better its chances, so it has failed. The cards were just looked at (engines.look)."""
    r = c.execute("SELECT care, pin FROM queue WHERE id = ?", (run["id"],)).fetchone()
    kept = r["pin"] if care.OTHER not in care.of(r["care"]) else None  # the card root said (not the one chosen here the last time)
    better = None if kept or eng.room is None else max(
        (e for e in all_ if e is not eng and e.room is not None and not e.aside and e.room > eng.room), key=lambda e: e.room, default=None)
    what = care.for_card(r["care"], better=better is not None, taken=engines.taken(eng, all_), hopeless=eng.short == _key(_models(c, run["id"])))
    return (what, better.id if what == care.OTHER else kept or (r["pin"] if what == care.EMPTY else None)) if what else None


def _worth_another(c, run: dict, error: str | None) -> bool:
    """A job the card or its driver failed, not for want of memory (_with_care sees to that): run once more, on any
    card. Such a fault often passes, and it says nothing about the job."""
    return (engines.its_own(error) and not engines.short_of_memory(error)
            and care.AGAIN not in care.of(c.execute("SELECT care FROM queue WHERE id = ?", (run["id"],)).fetchone()[0]))


def _try_again(c, run: dict, what: str, pin: str | None = None) -> None:
    """The job first in line again, with this measure."""
    kept = c.execute("SELECT care FROM queue WHERE id = ?", (run["id"],)).fetchone()[0]
    c.execute(f"UPDATE queue SET state = '{JOB.WAITING}', position=?, started_at=NULL, engine=NULL, why=NULL, pin=?, retried=1, care=? WHERE id=?",
              (_top(c), pin, care.plus(kept, what), run["id"]))
    c.commit()
    events.emit("queue.changed")


def _emptied_for(eng: engines.Engine) -> None:
    """An engine lets go of all it holds, and has done so when this returns (or was given five seconds): it does it
    between two jobs, so a job sent right after asking could start first."""
    from . import speed
    speed.free(eng)
    end = time.time() + 5
    while (eng.client.state(fresh=True) or {}).get("loaded") and time.time() < end:
        time.sleep(0.2)
    eng.models = frozenset()


INSPECT_LANE = "inspect"  # side.INSPECT (side.py imports this module)
LOADING = 180  # seconds a job handed to an engine may take to read models it did not hold: its memory is kept for it that long

MEMORY_WAIT = "Waiting for memory."  # how the line's first job that waits for the machine's memory says so (queue.why)


def _waits_said(c, all_: engines.Engines) -> None:
    """A job says it waits for memory only while an engine that takes jobs waits for it: once memory is free, the
    card that waited is stopped, or another job is first, the words go (they stayed, and a job seemed to wait for
    memory the machine had)."""
    off = engines.stopped(c)
    waited = [e.waits_for for e in all_ if getattr(e, "waits_for", None) and e.id not in off and not e.aside and not e.silent_since]
    for e in all_:
        if e.id in off:
            e.waits, e.waits_for = False, None
    c.execute(f"UPDATE queue SET why = NULL WHERE state = '{JOB.WAITING}' AND (why LIKE ? OR why = ?) AND id NOT IN ({','.join('?' * len(waited))})",
              (MEMORY_WAIT + "%", care.ALONE_TEXT, *waited))


def _lost_text(held: int, others: int, node: str | None = None, graph: str | None = None) -> str:
    """Why a job failed whose engine stopped under it every time, with the memory it held: what tells a job too
    large for the machine from one that ran beside others. node: the job's node that ran when the most was held,
    named as the workflow names it (graph: the job's, API format)."""
    out = f"The engine stopped {LOST_AT_MOST + 1} times while running this job, most likely for lack of memory."
    mem = _memory()
    if held and mem:
        out += f" Its engine held up to {_gb(held)} GB of the machine's {_gb(mem.total)} GB."
        step = _node_name(graph, node)
        if step:
            out += f" The most was held during the step {step}."
        if others:
            out += f" The other engines held {_gb(others)} GB at the same time."
    return out


def _node_name(graph: str | None, node: str | None) -> str | None:
    """A job's node as the user can find it: its title in quotes, and its type when the title is not the type."""
    try:
        n = json.loads(graph or "{}").get(str(node)) if node is not None else None
    except ValueError:
        n = None
    if not isinstance(n, dict):
        return None
    kind, title = n.get("class_type") or "", ((n.get("_meta") or {}).get("title") or "").strip()
    return f"“{title}” ({kind})" if title and title != kind else f"“{kind}”" if kind else None


def _gb(n: int) -> str:
    return f"{n / 2 ** 30:.0f}"


def _margin() -> float:
    """The share of the machine's memory never counted on (root's setting)."""
    from . import prefs
    return float(prefs.now().comfy.cards.margin) / 100


def _tried(r) -> bool:
    """Whether a job of the line ran before and went back for lack of memory, or with its engine stopped under it."""
    try:
        return bool(r["retried"]) or r["id"] in _lost
    except (IndexError, KeyError):  # (a row read without it)
        return False


def _first_try() -> float:
    """Root's setting: the share of what a job was seen to take that must be free for its first try."""
    try:
        from . import prefs
        return min(1.0, max(0.5, float(getattr(prefs.now().comfy.cards, "first_try", 100)) / 100))
    except Exception:  # noqa: BLE001 - no settings (a test's bare database)
        return 1.0


def _memory(policy_margin: float = 0.0):
    """The machine's memory as it is now (dispatch.Memory); None where the system does not say."""
    v = {}
    try:
        with open("/proc/meminfo") as f:
            for line in f:
                k, _, rest = line.partition(":")
                if k in ("MemTotal", "MemAvailable"):
                    v[k] = int(rest.split()[0]) * 1024
    except (OSError, ValueError):
        return None
    if len(v) < 2:
        return None
    return dispatch.Memory(free=v["MemAvailable"], total=v["MemTotal"], margin=int(v["MemTotal"] * policy_margin), first=_first_try())


def _ram_free() -> int | None:
    """The machine's memory that can still be taken, in bytes (Linux says; elsewhere not known)."""
    try:
        with open("/proc/meminfo") as f:
            for line in f:
                if line.startswith("MemAvailable:"):
                    return int(line.split()[1]) * 1024
    except OSError:
        pass
    return None


def _idle_to_empty(job: dispatch.Job | None, eng: engines.Engine, all_: engines.Engines, busy, mem, others) -> list[engines.Engine]:
    """The engines at rest that let go of the models they hold, so this job has the machine's memory it needs."""
    if job is None or mem is None:
        return []
    now = time.time()
    rest = {e.id: e for e in [*all_, *(all_.side or []), *([all_.shared] if all_.shared else [])]
            if e is not eng and e.id not in busy and not e.silent_since and now - _emptied_at.get(e.id, 0) > EMPTY_AGAIN}
    out = [rest[i] for i in dispatch.let_go(job, eng.ram, mem, others, {i: e.ram for i, e in rest.items() if e.ram})]
    _emptied_at.update({e.id: now for e in out})
    return out


EMPTY_AGAIN = 30  # seconds before an engine at rest is asked again
_emptied_at: dict[str, float] = {}


def _nobody() -> None:
    pass


# Queueing a job is a write to the queue and nothing else: it never talks to an engine, and never waits for one.
# Handing jobs to engines is the queue's worker's (background/queue.py). What queues a job calls wake(), so the
# worker looks now, not at its next half second. The worker puts its own wake here when the app starts.
wake: Callable[[], None] = _nobody


def tell(what: Callable[[], object]) -> None:
    """Something an engine has to be told (stop this job), told beside the request that asked: the request has done
    its own part (the queue's), and does not wait for an engine that may take seconds to answer. A failure is
    logged; the queue's worker sees how things stand at its next round either way."""
    def run():
        try:
            db.owned(what)()
        except Exception:  # noqa: BLE001
            import logging
            logging.getLogger(__name__).exception("telling the engine")
    threading.Thread(target=run, daemon=True, name="tell-engine").start()


def queued(c) -> None:
    """Jobs were just added: the worker is asked to hand jobs over. Nothing else is done for a job that waits.
    Called by what queues, after its writes are saved."""
    wake()


def _running_on(c, eng: engines.Engine, all_: engines.Engines) -> dict | None:
    return next((r for r in running_jobs(c) if all_.of(r) is eng), None)


def _silent(c, eng: engines.Engine) -> None:
    """The engine isn't answering. After a while a waiting job it may have been sent is let go, for another engine."""
    if eng.silent() > engines.SILENT_SECONDS:
        with _lock:
            c.execute(f"UPDATE queue SET engine = NULL WHERE state = '{JOB.WAITING}' AND engine = ?", (eng.id,))
            c.commit()


def _stall_minutes() -> int:
    """Root's setting: minutes without a sign of work after which a job is taken back. 0: never."""
    try:
        from . import prefs
        return int(getattr(prefs.now().comfy.cards, "stalled", 30) or 0)
    except Exception:  # noqa: BLE001 - no settings yet (a test without a database)
        return 30


def _stalled(run: dict, eng: engines.Engine) -> str | None:
    """Whether the engine has stopped working on its job: "cancelled" when the job was cancelled and the engine neither
    stopped it nor said anything since, "stalled" when it has said nothing at all (no step, no node, no preview, no
    log line) for as long as the setting allows. An engine whose doings are not heard here is not judged."""
    m = eng.monitor
    if m is None or not getattr(m, "connected", False):
        return None
    now = time.time()
    quiet = now - max(m.heard, m.connected_at, run["started_at"] or 0)
    asked = stopping.get(run["id"])
    if asked is not None and now - asked > CANCEL_PATIENCE and quiet > CANCEL_PATIENCE:
        return "cancelled"
    minutes = _stall_minutes()
    if minutes and eng.stuck_times:  # restarted for being stuck, and nothing ended well on it since: a card whose driver failed stalls again at once
        minutes = min(minutes, ON_TRIAL)
    return "stalled" if minutes and quiet > minutes * 60 else None


def _stuck(c, run: dict, eng: engines.Engine, all_: engines.Engines, cancelled: bool) -> None:
    """The engine stopped working on its job. The job is settled here, since the engine never will: cancelled if that
    was asked, else back first in line for any card (and failed once it has stalled too often). The engine gets no
    more jobs and is restarted, beside the queue: a restart that does not come back holds nothing up."""
    minutes = _stall_minutes()
    with _lock:
        if not c.execute(f"SELECT 1 FROM queue WHERE id = ? AND state = '{JOB.RUNNING}'", (run["id"],)).fetchone():
            return
        stopping.pop(run["id"], None)
        if cancelled:
            _finish(c, run["id"], JOB.CANCELLED, "cancelled")
        else:
            _lost[run["id"]] = _lost.get(run["id"], 0) + 1
            if _lost[run["id"]] > LOST_AT_MOST:
                _finish(c, run["id"], JOB.FAILED, STALLED.format(minutes=minutes, times=LOST_AT_MOST))
            else:
                c.execute(f"UPDATE queue SET state = '{JOB.WAITING}', position=?, engine=NULL, why=NULL, started_at=NULL WHERE id=?", (_top(c), run["id"]))
        c.commit()
        eng.stuck_times += 1
        again = eng.stuck_times > 1
        eng.stuck_since, eng.why, eng.models = time.time(), STUCK_AGAIN if again else STUCK, frozenset()
    import logging
    log = logging.getLogger(__name__)
    log.warning("engine %s stopped working on its job (%s): the job is settled here, the engine is restarted", eng.id, "cancelled, not obeyed" if cancelled else f"silent for {minutes} minutes")
    events.emit("job.queued", run["profile"], ids=[run["id"]])
    events.emit("queue.changed")
    if again:
        return  # restarting it did not help: left as it is, for root
    at = next((i for i, e in enumerate(all_) if e is eng), None)

    def restart() -> None:
        from . import manager
        try:
            manager.engine("restart", engines.service(at) if at is not None and len(all_) > 1 else None)
        except Exception as e:  # noqa: BLE001 - said, and the card stays as it is: stuck, with why
            log.warning("engine %s could not be restarted: %s", eng.id, e)
        wake()
    threading.Thread(target=restart, name="restart-stuck-engine", daemon=True).start()


def _unheard(c, eng: engines.Engine, all_: engines.Engines) -> None:
    """An engine that has not answered at all for as long as a job may go without a sign of work: its job is settled
    as a stalled one's is (_stuck), and the engine restarted. An engine that hangs answers nothing, so its job was
    never judged: it stayed "running" for good, and when it ran alone no other card was given a job either."""
    minutes = _stall_minutes()
    if minutes and eng.stuck_times:
        minutes = min(minutes, ON_TRIAL)
    if not minutes or eng.stuck_since or not eng.silent_since or time.time() - eng.silent_since < minutes * 60:
        return
    with _lock:
        run = _running_on(c, eng, all_)
    if run:
        _stuck(c, run, eng, all_, run["id"] in stopping)


def _restarted(eng: engines.Engine) -> bool:
    """A stuck engine that answers again with nothing in its queue has been restarted (by ComfyShelf, by root, with the
    machine): it is the queue's again."""
    if time.time() - eng.stuck_since < 5 or eng.stuck_times > 1:
        return False
    try:
        running, pending = eng.client.queue()
    except comfy.ComfyError:
        return False
    if running or pending:
        return False
    eng.stuck_since, eng.why, eng.failed, eng.aside_until = 0.0, "", 0, 0.0
    eng.answered()
    return True


def _no_room(error: str | None) -> str | None:
    """A job failed for want of disk space, not for a fault of its own: why, in a sentence. A video's encoder may only
    say that it saved nothing: that counts while a disk is short."""
    if room.no_space(error):
        return room.looked_again() or room.UNKNOWN
    return room.looked_again() if error == NO_FILE else None


def _back(c, run: dict, eng: engines.Engine, why: str) -> None:
    """A job that found no room to save goes back first in line. The queue is held meanwhile: by room.py, or, where the
    disks it knows have room (the engine wrote somewhere else), paused, so the job is not run again for nothing."""
    c.execute(f"UPDATE queue SET state = '{JOB.WAITING}', position=?, engine=NULL, why=NULL, started_at=NULL WHERE id=?", (_top(c), run["id"]))
    c.commit()
    if room.short() is None and not paused(c):
        set_paused(c, True, why=why)
        events.emit("queue.held", why=why)
    else:
        events.emit("queue.changed")


def _tick(c, eng: engines.Engine, all_: engines.Engines, settle_only: bool = False, lane: str | None = None) -> Callable[[], None] | None:
    """The engine's job settled if it ended, and the next one picked for it if it is free: how to hand that job over
    (done by the caller, beside the other engines' hand-overs), or None.
    settle_only: the engine that sees every card. Its job is settled here; what it is handed is speed.take's.
    lane: a side engine's (side.py): it takes only that lane's jobs, in their order."""
    client, alone = eng.client, len(all_) == 1 and lane is None
    if lane is None and not alone and eng.id in engines.stopped(c):
        return  # root stopped this card's engine: nothing to settle (its job went back in line), nothing to hand it
    if eng.stuck_since:  # it stopped working on a job (_stuck): nothing is handed to it until it has been restarted
        if not _restarted(eng):
            return
    if eng.silent_since and not alone:  # not answering: asked beside the queue, so the other cards are fed meanwhile
        engines.probe(eng)
        _silent(c, eng)
        _unheard(c, eng, all_)
        return
    with _lock:
        run = _running_on(c, eng, all_)
    if run:
        try:
            # The engine's queue first, then its history: ComfyUI writes a job's history before taking it off its
            # queue, so a job on neither, after these two questions in this order, was lost (a restart). Asked
            # the other way round, a job finishing between the two looked lost, and ran a second time.
            engine_running, engine_pending = client.queue()
            queued = run["id"] in engine_running or run["id"] in engine_pending
            ended = _ended(client, run["id"])
            if ended and ended[0] == JOB.CANCELLED and run["id"] not in stopping:  # interrupted, and nobody here asked: never silently gone
                ended = (JOB.FAILED, UNASKED)
        except comfy.ComfyError:
            eng.silent()
            _unheard(c, eng, all_)
            return  # the engine isn't answering: nothing to settle, nothing to hand it
        eng.answered()
        if queued and not ended and run["id"] in stopping and time.time() - _told.get(run["id"], 0) > TELL_AGAIN:
            # cancelled, and still at work: told again. The first telling can be lost (the engine did not answer in
            # time, busy as it was), and the job then ran to its end with its Cancel already pressed
            _told[run["id"]] = time.time()
            try:
                client.interrupt(run["id"])
            except comfy.ComfyError:
                pass  # the next round tells it again
        if queued and not ended and (how := _stalled(run, eng)):
            return _stuck(c, run, eng, all_, how == "cancelled")
        if queued and not ended:  # at work: how much of the machine's memory its process holds, the most seen kept (_learn, _seen)
            st = client.state() or {}  # (not engines.look: an engine still loading holds nothing yet, which look takes for models let go)
            ram, most = st.get("ram"), st.get("ram_most") or {}
            eng.job_ram = max(eng.job_ram, ram if isinstance(ram, int) else 0)
            if isinstance(st.get("steps"), list):  # where in the job it is: what it has still to take is kept room for (steps.py)
                eng.job_node, eng.job_steps = st.get("node"), st["steps"]
            if isinstance(most.get("ram"), int) and most["ram"] >= eng.job_ram and most.get("node") is not None:
                eng.job_ram, eng.job_ram_at = most["ram"], str(most["node"])  # the engine saw more, between two looks
        # what the ending needs from the engines is asked now, before the queue's lock: never while holding it
        said = None
        if ended and ended[0] == JOB.DONE and eng.room is not None:  # only an engine that says what it holds is asked
            said = client.state(fresh=True)
        elif ended and ended[0] == JOB.FAILED and engines.its_own(ended[1]):
            for e in all_:  # as the cards are now, the failed job's memory given back (_with_care)
                if not e.silent_since:
                    engines.look(e, fresh=True)
        no_room, once_more, with_care = None, False, None
        if ended and ended[0] == JOB.FAILED and run["source"] not in (TEXT_ONLY, PREVIEW) and (no_room := _no_room(ended[1])):
            try:
                client.forget_run(run["id"])  # it runs again under its id
            except comfy.ComfyError:
                return  # settled when the engine answers
        if ended and ended[0] == JOB.FAILED and not no_room and not settle_only and _worth_another(c, run, ended[1]):
            try:
                client.forget_run(run["id"])
                once_more = True
            except comfy.ComfyError:
                return
        elif ended and ended[0] == JOB.FAILED and not no_room and not settle_only and lane is None and engines.short_of_memory(ended[1]) \
                and (with_care := _with_care(c, run, eng, all_)):
            try:
                client.forget_run(run["id"])
            except comfy.ComfyError:
                return
        with _lock:
            if not c.execute(f"SELECT 1 FROM queue WHERE id = ? AND state = '{JOB.RUNNING}'", (run["id"],)).fetchone():
                return  # settled meanwhile (cancelled, stopped): the next tick goes on from there
            if no_room:
                _back(c, run, eng, no_room)
                if settle_only:
                    from . import speed
                    speed.free(eng)
                return
            if once_more:
                eng.models = frozenset()
                eng.fault(ended[1] or "", alone)
                _try_again(c, run, care.AGAIN, run["pin"])
                return
            if with_care:
                eng.models = frozenset()
                if with_care[0] == care.OTHER:
                    eng.fault(ended[1] or "", alone)
                _try_again(c, run, *with_care)
                return
            if ended:
                if ended[0] == JOB.DONE:
                    eng.fine()
                    _learn(c, said, run["id"], eng.job_ram, eng.job_steps)
                elif ended[0] == JOB.FAILED and engines.its_own(ended[1]):
                    eng.models = frozenset()  # what it held is gone with the failure, or in doubt
                    if settle_only:  # on every card: tried once on one card instead (speed.py)
                        eng.fault(ended[1] or "", alone)
                        from . import speed
                        speed.failed(ended[1])
                        speed.free(eng)
                        c.execute(f"UPDATE queue SET state = '{JOB.WAITING}', position=?, engine=NULL, why=NULL, started_at=NULL WHERE id=?", (_top(c), run["id"]))
                        c.commit()
                        return
                    if engines.short_of_memory(ended[1]):  # everything tried: the job's, unless jobs of other models fail too
                        eng.ran_short(_key(_models(c, run["id"])), ended[1] or "", alone)
                    else:
                        eng.fault(ended[1] or "", alone)
                if ended[0] == JOB.FAILED and (told := care.told(c.execute("SELECT care FROM queue WHERE id = ?", (run["id"],)).fetchone()[0])):
                    ended = (ended[0], ended[1], "\n".join(x for x in (ended[2] if len(ended) > 2 else None, told) if x))
                _finish(c, run["id"], *ended)
                c.commit()
                if settle_only:  # the cards are their own engines' again
                    from . import speed
                    speed.free(eng)
            elif not queued and stopping.pop(run["id"], None) is not None:
                # cancelled, and its engine forgot it (restarted before, or while, being told to stop): it is
                # cancelled. Put back in line as a lost job is, it ran again, every time it was cancelled
                eng.models = frozenset()
                _lost.pop(run["id"], None)
                _lost_ram.pop(run["id"], None)
                _finish(c, run["id"], JOB.CANCELLED, "cancelled")
                c.commit()
            elif not queued:  # the engine forgot it: restarted. Back first in line, for any engine
                eng.fault("The engine restarted while a job was running.", alone)
                eng.models = frozenset()  # restarted: it holds nothing
                _seen(c, run["id"], eng.job_ram, eng.job_steps)  # what it held when last seen: the job is not run beside another again without room for that
                _lost[run["id"]] = _lost.get(run["id"], 0) + 1
                busy = {r[0] for r in c.execute(f"SELECT engine FROM queue WHERE state = '{JOB.RUNNING}' AND id != ?", (run["id"],))}
                others = sum(e.job_ram for e in [*all_, *all_.side] if e is not eng and e.id in busy)  # those running a job now
                was = _lost_ram.get(run["id"], (0, 0, None))
                _lost_ram[run["id"]] = (max(was[0], eng.job_ram), max(was[1], others), eng.job_ram_at if eng.job_ram >= was[0] else was[2])
                if _lost[run["id"]] > LOST_AT_MOST:
                    # the same job, its engine gone each time (out of memory, most often): run again it would only
                    # take the engine down again, every few minutes, for good
                    _lost.pop(run["id"])
                    _finish(c, run["id"], JOB.FAILED, _lost_text(*_lost_ram.pop(run["id"]), graph=run["graph"]))
                else:
                    kept = c.execute("SELECT care FROM queue WHERE id = ?", (run["id"],)).fetchone()[0]
                    if lane is None and busy & {e.id for e in all_} and care.ALONE not in care.of(kept):
                        kept = care.plus(kept, care.ALONE)  # most likely the machine's memory, taken by two jobs at once: the next time it runs alone
                    c.execute(f"UPDATE queue SET state = '{JOB.WAITING}', position=?, engine=NULL, why=NULL, care=? WHERE id=?", (_top(c), kept, run["id"]))
                c.commit()
            else:
                return
    if settle_only or eng.aside:
        return  # it kept failing jobs: left alone for a while (engines.py)
    if lane is None and not alone and not on_hold(c) and c.execute(f"SELECT EXISTS (SELECT 1 FROM queue WHERE state = '{JOB.WAITING}')").fetchone()[0]:  # is any job waiting: not how many (counting a long queue, at every round)
        for i, e in enumerate(all_):  # each card as it is now (asked without the queue's lock, at most once a second each)
            if not e.silent_since:
                engines.look(e)
                engines.name(e, i)
    clear = _wait_for_the_card(c, eng, all_) if lane is None and not on_hold(c) else set()
    with _lock:
        policy = _policy()
        lanes = _lanes(lane, all_, eng, c)
        if on_hold(c):  # nothing is handed over but what someone waits for at a window (a prompt rewritten, a preview): seconds of work, and held back it would keep its window waiting for as long as the queue is paused
            lanes += f" AND {WAITED_FOR}"
        from . import archive
        held = archive.holding(c) | clear  # waiting for a model to come back from the archive, or for this card to be free of other programs
        # a job kept or held for a card that is stopped or not one of the machine's any more is any card's
        usable = {e.id for e in [*all_, *all_.side]} - (set() if alone else engines.stopped(c))
        ok = lambda v: v if v in usable else None  # noqa: E731
        # the first jobs in line that this engine may take: those kept or held for another card are not counted in
        # the window (twenty jobs pinned to the other card first, and this card found nothing to do)
        theirs = sorted(usable - {eng.id})
        not_theirs = "".join(f" AND coalesce({col}, '') NOT IN ({','.join('?' * len(theirs))})" for col in ("engine", "pin")) if theirs else ""
        rows = [r for r in c.execute(f"SELECT id, engine, pin, skips, source, care FROM queue WHERE state = '{JOB.WAITING}'{lanes}{not_theirs} ORDER BY position, created_at LIMIT ?",
                                     (*theirs, *theirs, policy.window + len(_taking) + len(held))).fetchall() if r["id"] not in _taking and r["id"] not in held][:policy.window]
        if alone or lane:  # one engine, or a side engine: the line's order, as ever
            line = [dispatch.Job(r["id"], ok(r["engine"]), pin=ok(r["pin"])) for r in rows]
            took = dispatch.pick(line, eng.id, policy=policy)
        else:
            where = eng.client.models_dir
            if theirs:  # the line's first job, when it is another card's and runs alone: this card starts nothing before it (it is not among the rows)
                first = next((r for r in c.execute(f"SELECT id, engine, pin, care FROM queue WHERE state = '{JOB.WAITING}'{lanes} ORDER BY position, created_at LIMIT ?",
                                                   (len(_taking) + len(held) + 1,)) if r["id"] not in _taking and r["id"] not in held), None)
                if first and care.ALONE in care.of(first["care"]) and (ok(first["engine"]) or ok(first["pin"])) not in (None, eng.id):
                    rows = [r for r in rows if r["source"] == TEXT_ONLY]
            line = [dispatch.Job(r["id"], ok(r["engine"]), _models(c, r["id"]), ok(r["pin"]), r["skips"], _need(c, r["id"], where), _ram(c, r["id"], where), _tried(r),
                                 alone=care.ALONE in care.of(r["care"]), urgent=r["source"] == TEXT_ONLY) for r in rows]  # the prompt helper's: someone waits for the answer
            # each other engine: what it holds, and the job it runs or was just handed with what that job will take
            jobs_of = {all_.of(r).id: r["id"] for r in running_jobs(c)} | {e: p for p, e in _taking.items()}
            keep = _kept_for_inspect(all_, c)
            away = engines.stopped(c)
            # (what its job will take is kept for it only while it may still be reading models in: once they are in,
            # the machine's free memory shows them. Kept for good, a card running job after job with the same models,
            # as Inspect does, held back memory it never took, and the line's first job waited for nothing)
            now = time.time()
            others = {e.id: dispatch.Card(_holds(c, e), e.room, e.id in jobs_of, usable=not (e.id in away or e.aside or e.silent_since or e.stuck_since or e is keep),
                                          alone=e.id in jobs_of and care.ALONE in _care(c, jobs_of[e.id]), ram_now=e.ram, ram_job=_to_come(c, e, jobs_of[e.id], where, now) if e.id in jobs_of else None)
                      for e in all_ if e is not eng}
            mem = _memory(policy_margin=_margin())
            took = dispatch.pick(line, eng.id, _holds(c, eng), others, policy, eng.room, mem, eng.ram)
            # nothing taken for want of memory: the card says so, and so does the job it waits for (it looks idle with jobs waiting)
            by_itself = next((j for j in line if j.alone), None) if not took and any(x.busy for x in others.values()) else None
            wait = None if took or by_itself else dispatch.waits_for_memory(line, eng.id, others, policy, eng.room, mem, eng.ram)
            eng.waits = wait is not None
            eng.waits_for = wait[0].id if wait else by_itself.id if by_itself else None
            if by_itself:
                c.execute("UPDATE queue SET why = ? WHERE id = ? AND coalesce(why, '') != ?", (care.ALONE_TEXT, by_itself.id, care.ALONE_TEXT))
                c.commit()
            if wait:
                say = f"{MEMORY_WAIT} It needs {_gb(wait[1])} GB and {_gb(wait[2])} GB are free."
                c.execute("UPDATE queue SET why = ? WHERE id = ? AND coalesce(why, '') != ?", (say, wait[0].id, say))
                c.commit()
            from . import speed
            short = wait[0] if wait else took.job if took else None
            for e in _idle_to_empty(short, eng, all_, jobs_of, mem, others):
                tell(functools.partial(speed.free, e))
            if not took and keep is not None and eng is not keep:
                # nothing of its own to run (none waits, or the first waits for memory and none fits beside it): a card
                # with nothing to do takes Inspect jobs too, rather than leave them all to the card kept for them. The
                # first jobs of their line, as far as the window goes; the job waited for still comes first, so one is
                # taken only if the machine keeps room for that job
                more = [r for r in c.execute(f"""SELECT id, engine, pin, skips, source, care FROM queue WHERE state = '{JOB.WAITING}' AND lane = ?{not_theirs}
                                                 ORDER BY position, created_at LIMIT ?""", (INSPECT_LANE, *theirs, *theirs, policy.window + len(_taking) + len(held)))
                        if r["id"] not in _taking and r["id"] not in held][:policy.window]
                if more and not on_hold(c):
                    spare = [dispatch.Job(r["id"], ok(r["engine"]), _models(c, r["id"]), ok(r["pin"]), r["skips"], _need(c, r["id"], where), _ram(c, r["id"], where), _tried(r)) for r in more]
                    took = dispatch.pick(([wait[0]] if wait else []) + spare, eng.id, _holds(c, eng), others, policy, eng.room, mem, eng.ram)
        nxt = took and c.execute(f"SELECT * FROM queue WHERE id = ? AND state = '{JOB.WAITING}'", (took.job.id,)).fetchone()
        nxt = dict(nxt) if nxt else None
        if nxt:
            _taking[nxt["id"]] = eng.id  # being handed to this engine: the others, handed out at the same time, pick past it
            # (it runs a job; the job it waits for, if it took another meanwhile, still says so)
            eng.waits, eng.waits_for = False, (eng.waits_for if eng.waits and nxt["id"] != eng.waits_for else None)
            held, eng.models = eng.models, _models(c, nxt["id"])  # and know what it will hold
            eng.job_ram, eng.job_ram_at, eng.job_node, eng.job_steps = 0, None, None, []
            eng.loading_until = 0.0 if eng.models and eng.models <= (held or frozenset()) else time.time() + LOADING  # models it holds already: nothing to read in
    if not nxt:
        return None

    def hand() -> None:  # the slow part (its pictures sent, the engine asked): run beside the other engines' (_each)
        sent = False
        try:
            given = care.of(nxt.get("care"))
            if given and given[-1] in (care.EMPTY, care.ALONE, care.CLEAR):
                for e in [eng, *(e for e in all_ if e is not eng and care.ALONE in given and not e.silent_since)]:
                    _emptied_for(e)
            sent = _hand(db.connect(), eng, all_, nxt, took, client)
        finally:
            with _lock:
                _taking.pop(nxt["id"], None)
                if not sent:
                    eng.models = held  # not handed over: it holds what it held
    return hand


def _care(c, pid: str) -> tuple[str, ...]:
    r = c.execute("SELECT care FROM queue WHERE id = ?", (pid,)).fetchone()
    return care.of(r[0]) if r else ()


def _wait_for_the_card(c, eng: engines.Engine, all_: engines.Engines) -> set[str]:
    """The jobs that ran out of memory on a card another program was using, and wait for one that is free of it
    (care.CLEAR): those this card must not take now, each saying why. Once the card is free they say nothing."""
    jobs = [dict(r) for r in c.execute(f"SELECT id, why, pin FROM queue WHERE state = '{JOB.WAITING}' AND care IS NOT NULL AND (',' || care || ',') LIKE '%,{care.CLEAR},%'")]
    if not jobs:
        return set()
    if len(all_) == 1:
        engines.look(eng)  # (with several, each card was just looked at)
    now = engines.taken(eng, all_)
    say = care.waits_text(eng.label or "the card", now) if now >= care.TAKEN else None
    with _lock:
        for j in jobs:
            if j["why"] != say and j["pin"] in (None, eng.id):
                c.execute(f"UPDATE queue SET why = ? WHERE id = ? AND state = '{JOB.WAITING}'", (say, j["id"]))
        c.commit()
    return {j["id"] for j in jobs} if say else set()


def _before(h: dict, queued_at: float) -> bool:
    """An engine's record of a job is of a run that began before the job was queued (failed.again: queued anew)."""
    at = next((m[1].get("timestamp") for m in (h.get("status") or {}).get("messages") or []
               if isinstance(m, list) and len(m) > 1 and isinstance(m[1], dict) and m[0] == "execution_start"), None)
    return isinstance(at, (int, float)) and at / 1000 < queued_at


def _hand(c, eng: engines.Engine, all_: engines.Engines, nxt: dict, took, client) -> bool:
    """The job picked for this engine sent to it, unless the engine has it already (an answer lost) or is busy.
    Whether the engine has it now."""
    nxt["why"], passed = took.why, took.passed
    try:
        engine_running, engine_pending = client.queue()
        eng.answered()
        if nxt["id"] in engine_running or nxt["id"] in engine_pending:
            _started(c, nxt, eng)  # sent before, the answer lost (a timeout): the engine has it, so it is not sent again
            return True
        if engine_running:
            return False  # it still runs something (just handed, or interrupted and not yet done)
        said = client.history(nxt["id"])
        if said is not None and _before(said, nxt["created_at"]):
            client.forget_run(nxt["id"])  # a run from before it was queued again (it had failed): it runs now
        elif said is not None:  # sent before and already over: settled on the next tick
            _started(c, nxt, eng)
            return True
        with _lock:  # held for this engine before it is sent: if the answer is lost, no other engine is sent it too.
            # Only as it was when picked: another engine, handed out at the same time, may have taken it meanwhile
            if not c.execute(f"UPDATE queue SET engine = ? WHERE id = ? AND state = '{JOB.WAITING}' AND engine IS ?",
                             (eng.id, nxt["id"], nxt["engine"])).rowcount:
                return False
            c.commit()
        graph = json.loads(nxt["graph"])
        from . import shelf
        shelf.resolve(client, graph)  # a file moved since the job was queued (into its family's folder): found under its name
        from . import fp8
        fp8.keep(graph, client.models_dir)  # a plain 8-bit model is held at 8 bits, not at the 16 some cards take it to
        from . import archive
        need = archive.needed(c, client, graph) if archive.configured() else []
        if need:  # in the model archive: brought back first, the job held meanwhile (no engine takes it)
            archive.hold(c, nxt["id"], need)
            with _lock:
                c.execute("UPDATE queue SET engine = ?, why = ? WHERE id = ?", (nxt["engine"], archive.waiting_text(need), nxt["id"]))
                c.commit()
            events.emit("queue.changed")
            return False
        hand_in(c, nxt, client)
        client.queue_prompt(graph, prompt_id=nxt["id"], extra=_handed(c, nxt))
        if archive.configured():
            archive.used(c, graph, nxt["id"])  # loaded from the archive: brought back to the models folder once the job has them in memory
    except comfy.ComfyError as e:
        if e.starting or "not reachable" in str(e):
            _silent(c, eng)
            return False  # later (a timeout too: whether the engine took it is asked before sending again)
        if room.no_space(str(e)) or room.looked_again():
            return False  # no room for its pictures in the engine's input folder: it stays in line, and the queue is held
        with _lock:
            if c.execute(f"SELECT 1 FROM queue WHERE id = ? AND state = '{JOB.WAITING}'", (nxt["id"],)).fetchone():
                _finish(c, nxt["id"], JOB.FAILED, str(e))  # the engine refused it (a node it lacks, a bad value): the job's failure, not the engine's
                c.commit()
        return False
    eng.models = _models(c, nxt["id"])  # what it holds from now on
    if passed:  # the jobs it was taken ahead of: passed over once more (too often, and they are taken next)
        with _lock:
            c.execute(f"UPDATE queue SET skips = skips + 1 WHERE state = '{JOB.WAITING}' AND id IN ({','.join('?' * len(passed))})", passed)
            c.commit()
    if not _started(c, nxt, eng):  # cancelled while it was being sent: the engine lets go of it
        try:
            client.interrupt(nxt["id"])
            client._req("POST", "/queue", {"delete": [nxt["id"]]})
        except comfy.ComfyError:
            pass
    return True


def outputs_of(c, pid: str) -> dict:
    """What a finished job made, as its engine keeps it: asked of the engine that ran it (each engine keeps its own
    history), else what the live connection saw of it."""
    from . import context
    row = c.execute("SELECT engine FROM queue WHERE id = ?", (pid,)).fetchone()
    try:
        eng = context.engines.of(dict(row) if row else None)
        h = (context.comfy_client if eng is context.engines.first else eng.client).history(pid) or {}  # (the first's: the app's client)
    except comfy.ComfyError:
        h = {}
    run = context.monitor.run(pid) if context.monitor and not h.get("outputs") else None
    return h.get("outputs") or (run or {}).get("outputs") or {}


def _lanes(lane: str | None, all_: engines.Engines, eng: engines.Engine | None = None, c=None) -> str:
    """Which jobs an engine may take, as SQL (side.py):
    - a side engine: its lane's only;
    - the card kept for Inspect, while Inspect jobs wait: those only (the side lane's too, beside the side engines);
    - any other card: every job, but the side lane's while a side engine runs, and no Inspect job while the card
      kept for Inspect takes them."""
    from . import side
    if lane:
        return f" AND lane = '{lane}'"
    quick = bool(all_.side and side.answering(all_))
    keep = _kept_for_inspect(all_, c)
    if keep is not None:
        if eng is keep:
            return f" AND lane IN ('{side.INSPECT}', '{side.LANE}')"
        return " AND lane IS NULL"
    return " AND (lane IS NULL OR lane != 'side')" if quick else ""


def _kept_for_inspect(all_: engines.Engines, c) -> engines.Engine | None:
    """The card kept for Inspect, while Inspect jobs wait and it can take them (not stopped, answering, not the
    machine's only card); None otherwise."""
    from . import side
    n = side.reserved()
    if not n or c is None or len(all_) < 2 or n > len(all_):
        return None
    eng = all_.all[n - 1]
    if eng.id in engines.stopped(c) or eng.silent_since or eng.aside:
        return None
    waiting = c.execute(f"SELECT 1 FROM queue WHERE state = '{JOB.WAITING}' AND lane IN ('{side.INSPECT}', '{side.LANE}') LIMIT 1").fetchone()
    return eng if waiting else None


def _started(c, nxt, eng: engines.Engine) -> bool:
    """The job handed to the engine is running; False when it is no longer waiting (cancelled meanwhile)."""
    with _lock:
        n = c.execute(f"UPDATE queue SET state = '{JOB.RUNNING}', started_at=?, engine=?, why=? WHERE id=? AND state = '{JOB.WAITING}'",
                      (time.time(), eng.id, care.label(nxt.get("care")) or nxt.get("why") or None, nxt["id"])).rowcount
        c.commit()
    if n:
        events.emit("job.started", nxt["profile"], id=nxt["id"])
    return bool(n)


# ---------------------------------------------------------------- what the Queue tab does
class QueueError(Exception):
    pass


def _numbers(lo: float, hi: float, n: int) -> list[float]:
    return [lo + (hi - lo) * (i + 1) / (n + 1) for i in range(n)]


def move(c, ids: list[str], to: str, ref: str | None = None) -> dict:
    """Move waiting jobs, as one block in the order given (the list's order as seen, sorted or not), to the top or
    bottom, one place up or down, or before/after another job. Up and down go by the selected job furthest that
    way: the block lands just past the nearest job that isn't moving."""
    with _lock:
        # each job's id and place alone, as one value from the index (ix_queue_waiting holds no id; ix_queue_line does):
        # read whole, every waiting job's workflow came with it (1.5 s and 1.7 GB for a hundred thousand jobs)
        line = c.execute(f"""SELECT json_group_array(json_array(id, position)) FROM (SELECT id, position FROM queue INDEXED BY ix_queue_line
                             WHERE state = '{JOB.WAITING}' ORDER BY position, id)""").fetchone()[0]
        pending = [{"id": i, "position": p} for i, p in json.loads(line)]
        by_id, wanted = {it["id"]: it for it in pending}, set(ids)
        moving = [by_id[i] for i in dict.fromkeys(ids) if i in by_id]
        rest = [it for it in pending if it["id"] not in wanted]
        if not moving:
            return {"moved": 0, "skipped": len(ids)}
        if to in ("up", "down"):
            pos = [i for i, it in enumerate(pending) if it["id"] in wanted]
            if to == "up":
                above = [it for it in pending[:pos[0]] if it["id"] not in wanted]
                to, ref = ("before", above[-1]["id"]) if above else ("top", None)
            else:
                below = [it for it in pending[pos[-1] + 1:] if it["id"] not in wanted]
                to, ref = ("after", below[0]["id"]) if below else ("bottom", None)
        if to == "top":
            at = 0
        elif to == "bottom":
            at = len(rest)
        elif to in ("before", "after"):
            k = next((i for i, it in enumerate(rest) if it["id"] == ref), None)
            if k is None:
                raise QueueError("That job is no longer waiting.")
            at = k + (to == "after")
        else:
            raise QueueError("The job cannot be moved there.")
        order = rest[:at] + moving + rest[at:]
        if [it["id"] for it in order] == [it["id"] for it in pending]:
            return {"moved": 0, "skipped": len(ids) - len(moving)}
        lo = rest[at - 1]["position"] if at > 0 else (rest[0]["position"] - len(moving) - 1 if rest else 0.0)
        hi = rest[at]["position"] if at < len(rest) else lo + len(moving) + 1
        c.executemany("UPDATE queue SET position=? WHERE id=?", [(n, it["id"]) for it, n in zip(moving, _numbers(lo, hi, len(moving)))])
        c.commit()
        events.emit("queue.changed")
        return {"moved": len(moving), "skipped": len(ids) - len(moving)}


def pin(c, ids: list[str], engine: str | None) -> dict:
    """Run on: these waiting jobs run on this engine and no other (None: on any again). {pinned}"""
    with _lock:
        n = 0
        for i in range(0, len(ids), 900):
            part = ids[i:i + 900]
            n += c.execute(f"UPDATE queue SET pin = ? WHERE state = '{JOB.WAITING}' AND id IN ({','.join('?' * len(part))})", (engine, *part)).rowcount
        c.commit()
    events.emit("queue.changed")
    return {"pinned": n}


def send_anyway(c, ids: list[str]) -> int:
    """These jobs no longer wait for a card free of other programs' work (care.CLEAR). How many."""
    n = 0
    with _lock:
        for i in ids:
            r = c.execute(f"SELECT care FROM queue WHERE id = ? AND state = '{JOB.WAITING}'", (i,)).fetchone()
            if r and care.CLEAR in care.of(r["care"]):
                now = ",".join(care.ANYWAY if m == care.CLEAR else m for m in care.of(r["care"]))
                n += c.execute("UPDATE queue SET care = ?, why = NULL WHERE id = ?", (now, i)).rowcount
        c.commit()
    if n:
        events.emit("queue.changed")
        wake()
    return n


def cancel(c, client, ids: list[str], wait: bool = True) -> dict:
    """Take waiting jobs out of the line; interrupt the running ones among them, each on its engine. The engine's
    history then ends such a job, as cancelled or, when it finished first, as done: its end is written once, when it
    has ended. client: the engines, or one engine's client. wait False (a request): the engines are told beside the
    caller, which has the queue's part done and returns."""
    all_ = engines.some(client)
    with _lock:
        wanted = list(dict.fromkeys(ids))
        runs = [r for r in running_jobs(c) if r["id"] in wanted]
        at_work = {r["id"] for r in runs}
        gone = _cancel_waiting(c, [p for p in wanted if p not in at_work])
        from . import placeholders
        placeholders.sync(c)  # a running job's row leaves the gallery now, not at the next tick
    for r in runs:  # told to stop: the Queue says so until its engine has let go (in the middle of a step, that can take a while)
        stopping[r["id"]] = _told[r["id"]] = time.time()
    for k in [k for k, t in stopping.items() if time.time() - t > 3600]:
        stopping.pop(k, None)
    for k in [k for k in _told if k not in stopping]:
        _told.pop(k, None)
    def interrupt():  # the engines are asked with the queue free for others
        for r in runs:
            all_.of(r).client.interrupt(r["id"])
    if runs and not wait:
        tell(interrupt)
    else:
        interrupt()
    return {"cancelled": len(gone) + len(runs)}


def stop_soon(c, client) -> dict:
    """Stop, for a request: the queue is paused now (that is the queue's own), and the engines are told to let go of
    their jobs beside the caller (stop). The jobs are back first in line once the engines have. As stop answers."""
    with _lock:
        set_paused(c, True)
        runs = [r["id"] for r in running_jobs(c)]
    if runs:
        tell(lambda: stop(db.connect(), client))
    return {"stopped": runs[0] if runs else None, "requeued": runs[0] if runs else None, "all": runs}


def stop(c, client) -> dict:
    """Pause the queue now: every running job is interrupted and put back first in line, in the order they started,
    so nothing is lost. No tick runs meanwhile (it would read the interruption as the job's end); the queue's lock is
    held only to write, so New task and the Queue tab do not wait on the engines. client: the engines, or one
    engine's client. stopped, requeued: the first of them (None when nothing ran); all: every one."""
    all_ = engines.some(client)
    with _ticking:
        with _lock:
            set_paused(c, True)
            runs = running_jobs(c)
        if not runs:
            return {"stopped": None, "requeued": None, "all": []}
        for run in runs:
            try:
                all_.of(run).client.interrupt(run["id"])
            except comfy.ComfyError:
                pass
        for run in runs:
            cl = all_.of(run).client
            for _ in range(100):  # until the engine has let go of it (its history gets an interrupted entry)
                time.sleep(0.05)
                try:
                    if run["id"] not in cl.queue()[0]:
                        break
                except comfy.ComfyError:
                    break
            try:
                cl.forget_run(run["id"])  # that entry would read as its end when it runs again
            except comfy.ComfyError:
                pass
            cl.forget()
        with _lock:
            for run in reversed(runs):  # the one started first ends up first in line
                c.execute(f"UPDATE queue SET state = '{JOB.WAITING}', position=?, started_at=NULL, engine=NULL, why=NULL WHERE id=? AND state = '{JOB.RUNNING}'", (_top(c), run["id"]))
            c.commit()
    for run in runs:  # back in line: what shows them running (the cards, the queue, the gallery) is told
        events.emit("job.queued", run["profile"], ids=[run["id"]])
    return {"stopped": runs[0]["id"], "requeued": runs[0]["id"], "all": [r["id"] for r in runs]}


def release(c, eng_id: str) -> str | None:
    """The job an engine runs goes back first in line, for any engine (the engine is being stopped). Its id."""
    with _lock:
        r = c.execute(f"SELECT id, profile FROM queue WHERE state = '{JOB.RUNNING}' AND engine = ?", (eng_id,)).fetchone()
        if r is None:
            return None
        c.execute(f"UPDATE queue SET state = '{JOB.WAITING}', position=?, engine=NULL, why=NULL, started_at=NULL WHERE id=?", (_top(c), r["id"]))
        c.commit()
        from . import placeholders
        placeholders.sync(c)  # its image-to-be leaves the gallery
    events.emit("job.queued", r["profile"], ids=[r["id"]])
    return r["id"]


def clear(c) -> int:
    """Every waiting job cancelled."""
    with _lock:
        return len(_cancel_waiting(c, None))


def prompts_of(c, ids: list[str]) -> list[str]:
    """The prompts of some jobs, recorded now when not seen yet (their full text, from the job), so a collection
    or tags set on them before their images exist are there when the images arrive. Their hashes."""
    hashes = set()
    for pid in ids:
        try:
            from . import comfymeta
            meta = comfymeta.parse_graph(graph_of(c, pid) or {})
        except Exception:  # not a workflow we understand: no prompt to name
            continue
        if meta.get("prompt_hash"):
            db.remember_prompt(c, meta)
            hashes.add(meta["prompt_hash"])
    c.commit()
    return sorted(hashes)
