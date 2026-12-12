"""ComfyShelf's own queue. Jobs wait in the database, in order; the engine is handed one at a time, the next
in line when it has nothing running. So the queue survives restarts, and moving, pausing, stopping and
cancelling are database work: nothing is taken out of ComfyUI and put back.

A job keeps one id from the moment it is queued: the engine runs it under that id (ComfyUI takes a client's
prompt_id), so submissions, the live preview and the canvas's run status all see the same job.

States: waiting (in line), running (handed to the engine), done, failed, cancelled. Finished jobs stay
for the Queue tab's list of what ran; the oldest are trimmed."""
from __future__ import annotations

import json
import re
import threading
import time
import uuid
from collections.abc import Callable

from . import comfy, db, events
from .states import ACTIVE, ENDED, IMG, JOB, sql_in

KEEP_FINISHED = 300
_lock = threading.RLock()


def paused(c) -> bool:
    return db.get_setting(c, "queue_paused") == "1"


def set_paused(c, on: bool) -> bool:
    db.set_setting(c, "queue_paused", "1" if on else "0")
    c.commit()
    return on


def _top(c) -> float:
    r = c.execute(f"SELECT MIN(position) FROM queue WHERE state IN {sql_in(ACTIVE)}").fetchone()[0]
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


def mark(node_id) -> str:
    """A node's id as it is in the names of the files it saves."""
    return re.sub(r"[^0-9A-Za-z]+", "-", str(node_id))


def in_space(graph: dict, slug: str) -> dict:
    """The job's files saved under the space's own folder of the staging folder (.staging/<slug>/...), so the
    watcher files them into that space. Each node that saves files names them after itself (cs-<its id>): where
    files go is ComfyShelf's to decide, and a file says which output node made it (labels.sent_with)."""
    out = {}
    for k, n in graph.items():
        if isinstance(n, dict) and "filename_prefix" in (n.get("inputs") or {}):  # a text, or a link to another node's: ours either way
            n = {**n, "inputs": {**n["inputs"], "filename_prefix": f"{slug}/cs-{mark(k)}"}}
        out[k] = n
    return out


_labels: dict[str, dict | None] = {}  # job -> the labels in its workflow (read once; give() writes them and forgets them here)


def own_labels(row) -> dict | None:
    """The collection and tags a job was queued with (its first output node's that has any), from its queue row."""
    try:
        by_node = ((json.loads(row["extra"] or "{}").get("extra_pnginfo") or {}).get("comfyshelf") or {}).get("labels") or {}
    except (ValueError, TypeError, AttributeError):
        return None
    return next((v for v in by_node.values() if isinstance(v, dict) and any(v.values())), None)


def given(c, row) -> dict:
    """What a queued job gives its images, over its prompt's: its own collection, tags and other attributes. The
    canvas's output node's (in the job, so the file carries them), else what New task or the Attributes window gave it
    (submissions, by the job's id). {} when it gives none of its own."""
    pid = row["id"]
    if pid not in _labels:
        whole = row if "extra" in row.keys() else c.execute("SELECT extra FROM queue WHERE id = ?", (pid,)).fetchone()  # a listed row: its workflow read here, once
        _labels[pid] = own_labels(whole) if whole else None
        for k in list(_labels)[:-20000]:
            _labels.pop(k)
    own = _labels[pid]
    if own:
        return dict(own)
    r = c.execute("SELECT labels FROM submissions WHERE prompt_id = ? AND labels IS NOT NULL ORDER BY id DESC LIMIT 1", (pid,)).fetchone()
    try:
        got = json.loads(r[0]) if r else {}
    except ValueError:
        return {}
    return got if isinstance(got, dict) else {}


def given_many(c, rows) -> dict[str, dict]:
    """given() for many jobs at once, by id: the submissions read in a few queries instead of one per job."""
    out, ask = {}, []
    for row in rows:
        pid = row["id"]
        if pid not in _labels:
            out[pid] = given(c, row)  # its workflow read once; the next call finds it kept
        elif _labels[pid]:
            out[pid] = dict(_labels[pid])
        else:
            ask.append(pid)
    for i in range(0, len(ask), 500):
        chunk = ask[i:i + 500]
        for r in c.execute(f"SELECT prompt_id, labels FROM submissions WHERE labels IS NOT NULL AND prompt_id IN ({','.join('?' * len(chunk))}) ORDER BY id", chunk):
            try:
                got = json.loads(r[1])
            except ValueError:
                got = {}
            out[r[0]] = got if isinstance(got, dict) else {}  # the latest wins, as in given()
    return {pid: out.get(pid, {}) for pid in (row["id"] for row in rows)}


def image_of(c, row, graph: dict | None = None) -> int | None:
    """A finished job's image, once it has arrived (the first, when it made several)."""
    from . import workflow
    if row["state"] != JOB.DONE:
        return None
    sig = workflow.signature(graph if graph is not None else json.loads(row["graph"]))
    r = c.execute(f"SELECT id FROM images WHERE gen_sig = ? AND profile = ? AND missing = {IMG.PRESENT} ORDER BY id LIMIT 1", (sig, row["profile"])).fetchone()
    return r[0] if r else None


def give(c, ids: list[str], attr: str, value, done: bool = False) -> int:
    """Queued jobs give their images this value of an attribute; None: none of their own (their prompt's). Kept in
    the job for a canvas's output node (a waiting job's files carry it), and in its submission, which the images find
    by the job's workflow when they arrive. How many jobs."""
    from . import workflow
    n = 0
    for pid in ids:
        row = c.execute(f"SELECT * FROM queue WHERE id = ? AND state IN {sql_in((*ACTIVE, JOB.DONE) if done else ACTIVE)}", (pid,)).fetchone()
        if row is None:
            continue
        _labels.pop(pid, None)  # read from the job itself, and again once changed below
        want = given(c, row)
        _labels.pop(pid, None)
        if value is None and attr not in want:
            continue  # none of its own already
        if value is None:
            want.pop(attr, None)
        else:
            want[attr] = value
        ex = json.loads(row["extra"] or "{}")
        by_node = ((ex.get("extra_pnginfo") or {}).get("comfyshelf") or {}).get("labels")
        if isinstance(by_node, dict) and by_node:
            for k, v in by_node.items():
                v = dict(v or {})
                if value is None:
                    v.pop(attr, None)
                else:
                    v[attr] = value
                by_node[k] = v
            c.execute("UPDATE queue SET extra = ? WHERE id = ?", (json.dumps(ex), pid))
        if c.execute("SELECT 1 FROM submissions WHERE prompt_id = ?", (pid,)).fetchone():
            c.execute("UPDATE submissions SET labels = ? WHERE prompt_id = ?", (json.dumps(want), pid))
        else:
            c.execute("INSERT INTO submissions (prompt_id, gen_sig, created, kind, labels, profile) VALUES (?, ?, ?, 'queue', ?, ?)",
                      (pid, workflow.signature(json.loads(row["graph"])), time.time(), json.dumps(want), row["profile"]))
        n += 1
    c.commit()
    return n


def add(c, graph: dict, workflow: dict | None = None, extra: dict | None = None, front: bool = False, source: str = "ComfyShelf",
        labels: dict[str, dict] | None = None, after: str | None = None, also: Callable[[str], None] | None = None) -> str:
    """Queue a job: at the end, or at the front (ahead of every waiting job; not the running one), or right after
    another job (the next of a batch sent to the front: the batch stays in its order). Its id.
    The job belongs to the request's user and space (users.py): its images go there. labels: the collection and
    tags of its output nodes, by node id (the canvas's); they travel in the images, and are theirs on arrival.
    also: writes that belong with the job (what was sent, in submissions), given its id and made in the same
    transaction, so no tick can hand the engine a job whose submission isn't written yet."""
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
    pid = str(uuid.uuid4())
    ex = dict(extra or {})
    if workflow is not None:
        ex["extra_pnginfo"] = {"workflow": workflow}
    if labels:
        ex["extra_pnginfo"] = {**(ex.get("extra_pnginfo") or {}), "comfyshelf": {"labels": {mark(k): v for k, v in labels.items()}}}
    profile, user = (w.profile["id"], w.user["id"]) if w else (users.ROOT_PROFILE, None)
    graph = in_space(graph, w.profile["slug"] if w else users.own_slug(users.ROOT))
    with _lock:
        c.execute("INSERT INTO queue (id, position, state, graph, extra, created_at, source, profile, user) VALUES (?,?,?,?,?,?,?,?,?)",
                  (pid, (_behind(c, after) if after else None) or (_top(c) if front else _bottom(c)), JOB.WAITING, json.dumps(graph), json.dumps(ex),
                   time.time(), source, profile, user))
        if also:
            also(pid)
        c.commit()
    events.emit("job.queued", profile, ids=[pid])
    if labels:
        from .attributes import creation
        creation.queued(c, graph, next(iter(labels.values())), profile)
    return pid


def _rows(c, states: tuple[str, ...]) -> list[dict]:
    q = ",".join("?" * len(states))
    return [dict(r) for r in c.execute(f"SELECT * FROM queue WHERE state IN ({q}) ORDER BY position, created_at", states).fetchall()]


def waiting(c) -> list[dict]:
    """Every waiting job, whole (its graph too), in line order. For what needs them all; see the three below."""
    return _rows(c, (JOB.WAITING,))


LIGHT = "id, position, state, source, created_at, started_at, finished_at, error, profile, user"  # a job without its workflow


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


def running(c) -> dict | None:
    r = _rows(c, (JOB.RUNNING,))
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


def _finish(c, pid: str, state: str, error: str | None = None) -> None:
    """A job ended: saved (committed), then said (job.ended; queue.empty, per space, when nothing is left)."""
    now = time.time()
    r = c.execute("SELECT graph, started_at, profile FROM queue WHERE id=?", (pid,)).fetchone()
    if r and state == JOB.DONE and r["started_at"]:
        from . import queue  # how long it took, for the estimates
        queue.learn(c, pid, json.loads(r["graph"]), now - r["started_at"])
    c.execute("UPDATE queue SET state=?, error=?, finished_at=? WHERE id=?", (state, error, now, pid))
    _record(c, [pid], state, error)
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
    """Only the last finished jobs are kept, and those of the run still going (counted when the queue runs empty)."""
    c.execute(f"DELETE FROM queue WHERE state IN {sql_in(ENDED)} AND finished_at <= ? AND id NOT IN "
              f"(SELECT id FROM queue WHERE state IN {sql_in(ENDED)} ORDER BY finished_at DESC LIMIT ?)",
              (float(db.get_setting(c, IDLE) or 0), KEEP_FINISHED))
    # how long jobs took: the estimates read the newest 2000 (queue.Estimator), so older ones only take room
    c.execute("DELETE FROM durations WHERE finished < (SELECT finished FROM durations ORDER BY finished DESC LIMIT 1 OFFSET 5000)")


def _cancel_waiting(c, ids: list[str] | None) -> list:
    """These waiting jobs (None: every one) cancelled together: one change, said once each, the queue's end noticed
    once. A job that is no longer waiting (it ran, it ended) is left as it is. The rows cancelled."""
    gone: list = []
    if ids is None:
        gone = c.execute(f"SELECT id, profile FROM queue WHERE state = '{JOB.WAITING}'").fetchall()
        c.execute(f"UPDATE queue SET state = '{JOB.CANCELLED}', error='cancelled', finished_at=? WHERE state = '{JOB.WAITING}'", (time.time(),))
    for i in range(0, len(ids or []), 900):
        chunk = ids[i:i + 900]
        q = ",".join("?" * len(chunk))
        gone += c.execute(f"SELECT id, profile FROM queue WHERE state = '{JOB.WAITING}' AND id IN ({q})", chunk).fetchall()
        c.execute(f"UPDATE queue SET state = '{JOB.CANCELLED}', error='cancelled', finished_at=? WHERE state = '{JOB.WAITING}' AND id IN ({q})", [time.time(), *chunk])
    _record(c, [r["id"] for r in gone], JOB.CANCELLED, "cancelled")
    _trim(c)
    c.commit()
    for r in gone:
        events.emit("job.ended", r["profile"], id=r["id"], state=JOB.CANCELLED, error="cancelled")
    if gone and not busy(c):
        _emptied(c)
    return gone


def _emptied(c) -> None:
    """The queue ran empty: what each space had done and failed since it was last empty (queue.empty)."""
    since = float(db.get_setting(c, IDLE) or 0)
    db.set_setting(c, IDLE, time.time())
    c.commit()
    per: dict[int | None, dict[str, int]] = {}
    for r in c.execute(f"SELECT profile, state FROM queue WHERE state IN {sql_in((JOB.DONE, JOB.FAILED))} AND finished_at > ?", (since,)):
        per.setdefault(r["profile"], {JOB.DONE: 0, JOB.FAILED: 0})[r["state"]] += 1
    for profile, n in per.items():
        events.emit("queue.empty", profile, **n)


def _ended(client: comfy.Client, pid: str) -> tuple[str, str | None] | None:
    """(state, error) once the engine's history has the job; None while it hasn't."""
    h = client.history(pid)
    if h is None:
        return None
    st = h.get("status") or {}
    if st.get("status_str") == "error":
        msgs = [m[1].get("exception_message") for m in st.get("messages", []) if isinstance(m, list) and len(m) > 1 and isinstance(m[1], dict)]
        interrupted = any(isinstance(m, list) and m and m[0] == "execution_interrupted" for m in st.get("messages", []))
        return (JOB.CANCELLED, "cancelled") if interrupted else (JOB.FAILED, "; ".join(x for x in msgs if x) or "failed")
    return JOB.DONE, None


_ticking = threading.Lock()  # one tick at a time; a tick asked for while one runs is that one


def tick(c, client: comfy.Client) -> None:
    """Settle the running job if the engine finished it (or lost it: a restart puts it back first in line), then
    hand the engine the next one when nothing runs and the queue isn't paused. Called every half second and
    whenever the queue is read.

    The engine is asked without holding the queue's lock (_lock): an engine that takes connections and never
    answers holds up this tick, not a New task, a cancel or the Queue tab. What the answers lead to is written
    under the lock, after checking the job is still where it was."""
    if not _ticking.acquire(blocking=False):
        return
    try:
        _tick(c, client)
        from . import placeholders
        with _lock:
            placeholders.sync(c)  # the gallery's queued images, as the queue is now
    finally:
        _ticking.release()


def _tick(c, client: comfy.Client) -> None:
    with _lock:
        run = running(c)
    if run:
        try:
            # The engine's queue first, then its history: ComfyUI writes a job's history before taking it off its
            # queue, so a job on neither, after these two questions in this order, was lost (a restart). Asked
            # the other way round, a job finishing between the two looked lost, and ran a second time.
            engine_running, engine_pending = client.queue()
            queued = run["id"] in engine_running or run["id"] in engine_pending
            ended = _ended(client, run["id"])
        except comfy.ComfyError:
            return  # the engine isn't answering: nothing to settle, nothing to hand it
        with _lock:
            if not c.execute(f"SELECT 1 FROM queue WHERE id = ? AND state = '{JOB.RUNNING}'", (run["id"],)).fetchone():
                return  # settled meanwhile (cancelled, stopped): the next tick goes on from there
            if ended:
                _finish(c, run["id"], *ended)
                c.commit()
            elif not queued:  # the engine forgot it: restarted. Back first in line
                c.execute(f"UPDATE queue SET state = '{JOB.WAITING}', position=? WHERE id=?", (_top(c), run["id"]))
                c.commit()
            else:
                return
    with _lock:
        if paused(c):
            return
        nxt = next_waiting(c)
    if not nxt:
        return
    try:
        engine_running, engine_pending = client.queue()
        if nxt["id"] in engine_running or nxt["id"] in engine_pending:
            _started(c, nxt)  # sent before, the answer lost (a timeout): the engine has it, so it is not sent again
            return
        if engine_running:
            return  # it still runs something (just handed, or interrupted and not yet done)
        if client.history(nxt["id"]) is not None:  # sent before and already over: settled on the next tick
            _started(c, nxt)
            return
        client.queue_prompt(json.loads(nxt["graph"]), prompt_id=nxt["id"], extra=json.loads(nxt["extra"] or "{}"))
    except comfy.ComfyError as e:
        if e.starting or "not reachable" in str(e):
            return  # later (a timeout too: whether the engine took it is asked before sending again)
        with _lock:
            if c.execute(f"SELECT 1 FROM queue WHERE id = ? AND state = '{JOB.WAITING}'", (nxt["id"],)).fetchone():
                _finish(c, nxt["id"], JOB.FAILED, str(e))  # the engine refused it (a node it lacks, a bad value)
                c.commit()
        return
    if not _started(c, nxt):  # cancelled while it was being sent: the engine lets go of it
        try:
            client.interrupt(nxt["id"])
            client._req("POST", "/queue", {"delete": [nxt["id"]]})
        except comfy.ComfyError:
            pass


def _started(c, nxt) -> bool:
    """The job handed to the engine is running; False when it is no longer waiting (cancelled meanwhile)."""
    with _lock:
        n = c.execute(f"UPDATE queue SET state = '{JOB.RUNNING}', started_at=? WHERE id=? AND state = '{JOB.WAITING}'", (time.time(), nxt["id"])).rowcount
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
        pending = waiting(c)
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
        return {"moved": len(moving), "skipped": len(ids) - len(moving)}


def cancel(c, client: comfy.Client, ids: list[str]) -> dict:
    """Take waiting jobs out of the line; interrupt the running one if it's among them. The engine's history then
    ends that one, as cancelled or, when it finished first, as done: its end is written once, when it has ended."""
    with _lock:
        run = running(c)
        wanted = list(dict.fromkeys(ids))
        interrupted = bool(run and run["id"] in wanted)
        gone = _cancel_waiting(c, [p for p in wanted if not (run and p == run["id"])])
        from . import placeholders
        placeholders.sync(c)  # their images-to-be leave the gallery now, not at the next tick
    if interrupted:  # the engine is asked with the queue free for others
        client.interrupt(run["id"])
    return {"cancelled": len(gone) + interrupted}


def stop(c, client: comfy.Client) -> dict:
    """Pause the queue now: the running job is interrupted and put back first in line, so nothing is lost. No tick
    runs meanwhile (it would read the interruption as the job's end); the queue's lock is held only to write, so New
    task and the Queue tab do not wait on the engine."""
    with _ticking:
        with _lock:
            set_paused(c, True)
            run = running(c)
        if not run:
            return {"stopped": None, "requeued": None}
        try:
            client.interrupt(run["id"])
        except comfy.ComfyError:
            pass
        for _ in range(100):  # until the engine has let go of it (its history gets an interrupted entry)
            time.sleep(0.05)
            try:
                if run["id"] not in client.queue()[0]:
                    break
            except comfy.ComfyError:
                break
        try:
            client._req("POST", "/history", {"delete": [run["id"]]})  # that entry would read as its end when it runs again
        except comfy.ComfyError:
            pass
        client.forget()
        with _lock:
            c.execute(f"UPDATE queue SET state = '{JOB.WAITING}', position=?, started_at=NULL WHERE id=? AND state = '{JOB.RUNNING}'", (_top(c), run["id"]))
            c.commit()
    return {"stopped": run["id"], "requeued": run["id"]}


def clear(c) -> int:
    """Every waiting job cancelled."""
    from . import placeholders
    with _lock:
        n = len(_cancel_waiting(c, None))
        placeholders.sync(c)
        return n
