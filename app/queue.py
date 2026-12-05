"""ComfyUI's queue, whoever queued the jobs: each job's settings, moving jobs, cancelling them,
the finished ones, and how long the rest will take.

ComfyUI runs pending jobs in order of their number. It has no call to reorder them, but /prompt
takes a number and the job's own id: a job is moved by taking it out of the queue and putting
it back with the same id, workflow and extra data (so its progress still goes to whoever queued
it) under a number between its new neighbours. ComfyUI's own queue panel shows the new order.

Estimates come from how long finished jobs took (kept here, ComfyUI forgets its history on
restart): the same model, size and steps when there are some, else the model's time per
megapixel-step, else everyone's.
"""
from __future__ import annotations

import statistics
import time

from . import comfy, comfymeta, db, families, live, naming, workflow
from .anatomy import Anatomy

_info: dict[str, dict] = {}  # prompt_id -> what a job is (parsing graphs on every poll is wasteful)
_since: dict[str, float] = {}  # prompt_id -> when it was first seen running (for jobs not sent from here)
_hist = {"at": 0.0, "key": None, "items": []}


def _what(c, pid: str, graph: dict) -> dict:
    """A job's summary (model, prompt, settings...) and what its duration depends on."""
    if pid in _info:
        return _info[pid]
    s = live.parse(graph)  # file names: aliases go on when shown (_public), so renaming shows at once
    model = w = h = steps = None
    try:
        a = Anatomy(graph)
        model, steps = a.model_file, a.value("steps")
        w, h = a.latent_size() or (None, None)
    except Exception:  # noqa: BLE001 - not a workflow we understand: no estimate for it
        pass
    s["key"] = {"model": model, "w": w, "h": h, "steps": steps if isinstance(steps, int) else None}
    s["family_label"] = families.label(s["family"]) if s.get("family") else None
    s["sig"] = workflow.signature(graph)  # the same job: same output
    _info[pid] = s
    for k in list(_info)[:-2000]:
        _info.pop(k)
    return s


def _items(q: dict, key: str) -> list[dict]:
    """ComfyUI's [number, id, workflow, extra data, outputs] items (or dicts with those), in run order."""
    out = []
    for it in q.get(key, []):
        if isinstance(it, dict):
            it = [it.get("number", it.get("priority")), it.get("prompt_id", it.get("id")), it.get("prompt"), it.get("extra_data")]
        if not isinstance(it, (list, tuple)) or len(it) < 2 or not isinstance(it[1], str):
            continue
        it = list(it) + [None] * 4
        out.append({"number": it[0] if isinstance(it[0], (int, float)) else 0, "id": it[1],
                    "graph": it[2] if isinstance(it[2], dict) else {}, "extra": it[3] if isinstance(it[3], dict) else {}})
    return sorted(out, key=lambda x: x["number"])  # ComfyUI gives its heap as it is


# ---------------------------------------------------------------- durations and estimates
def _timestamps(h: dict) -> tuple[float | None, float | None, str, str | None]:
    """(start, end, status, error) of a finished job, from its history entry."""
    st = h.get("status") or {}
    start = end = err = None
    for m in st.get("messages", []):
        if not (isinstance(m, list) and len(m) > 1 and isinstance(m[1], dict)):
            continue
        ev, d = m[0], m[1]
        if ev == "execution_start":
            start = d.get("timestamp")
        elif ev in ("execution_success", "execution_error", "execution_interrupted"):
            end = d.get("timestamp")
            if ev == "execution_error":
                err = d.get("exception_message") or "failed"
            elif ev == "execution_interrupted":
                err = "cancelled"
    status = "error" if err or st.get("status_str") == "error" else "done"
    return (start / 1000 if start else None), (end / 1000 if end else None), status, err


def learn(c, client: comfy.Client, limit: int = 200, key=None) -> list[dict]:  # with file names, not aliases
    """The latest finished jobs (newest first), keeping how long the successful ones took. Read
    again when a job ends (key: the running job and the queue's length) or every half minute."""
    if key == _hist["key"] and time.time() - _hist["at"] < 30:
        return _hist["items"]
    hist = client.get(f"/history?max_items={limit}") or {}
    out = []
    for pid, h in hist.items():
        p = h.get("prompt")
        graph = p[2] if isinstance(p, list) and len(p) > 2 and isinstance(p[2], dict) else {}
        start, end, status, err = _timestamps(h)
        s = _what(c, pid, graph)
        secs = end - start if start and end else None
        if status == "done" and secs and s["key"]["model"]:
            k = s["key"]
            c.execute("INSERT OR IGNORE INTO durations (prompt_id, model, width, height, steps, seconds, finished) VALUES (?,?,?,?,?,?,?)",
                      (pid, k["model"], k["w"], k["h"], k["steps"], secs, end))
        out.append({"id": pid, "status": status, "error": err, "seconds": secs, "finished": end,
                    **{k: v for k, v in s.items() if k not in ("key", "sig")}})  # file names: see _public
    c.commit()
    _hist.update(at=time.time(), key=key, items=sorted(out, key=lambda x: x["finished"] or 0, reverse=True))
    return _hist["items"]


class Estimator:
    """Seconds a job takes: the median of the same model/size/steps, else the model's (or everyone's)
    median seconds per megapixel-step times this job's."""

    def __init__(self, c, keep: int = 2000):
        rows = c.execute("SELECT model, width, height, steps, seconds FROM durations ORDER BY finished DESC LIMIT ?", (keep,)).fetchall()
        self.exact: dict[tuple, list[float]] = {}
        self.rate: dict[str, list[float]] = {}
        self.all: list[float] = []
        for r in rows:
            self.exact.setdefault((r["model"], r["width"], r["height"], r["steps"]), []).append(r["seconds"])
            work = self._work(r["width"], r["height"], r["steps"])
            if work:
                self.rate.setdefault(r["model"], []).append(r["seconds"] / work)
                self.all.append(r["seconds"] / work)

    @staticmethod
    def _work(w, h, steps) -> float | None:
        return (w * h / 1e6) * steps if w and h and steps else None

    def seconds(self, key: dict) -> float | None:
        same = self.exact.get((key["model"], key["w"], key["h"], key["steps"]))
        if same:
            return statistics.median(same)
        work = self._work(key["w"], key["h"], key["steps"])
        rates = self.rate.get(key["model"]) or self.all
        return statistics.median(rates) * work if work and rates else None


# ---------------------------------------------------------------- the queue
def _public(s: dict, names: tuple[dict, dict]) -> dict:
    return live.named({k: v for k, v in s.items() if k not in ("key", "sig")}, *names) | {"steps": s.get("steps")}


GROUPS = {
    "prompt": lambda j: j.get("prompt_alias") or j.get("positive") or "(no prompt)",
    "model": lambda j: j.get("model") or "?",
    "family": lambda j: j.get("family_label") or "?",
    "loras": lambda j: ", ".join(l["name"] for l in j.get("loras") or []) or "no LoRAs",
    "source": lambda j: j["source"],
}


def _area(j: dict) -> int:
    w, _, h = str(j.get("size") or "").partition("×")
    return int(w) * int(h) if w.isdigit() and h.isdigit() else 0


# the list's order when sorted (the queue's own order doesn't change): None sorts last
SORTS = {
    "prompt": lambda j: (j.get("prompt_alias") or j.get("positive") or "").lower(),
    "model": lambda j: (j.get("model") or "").lower(),
    "loras": lambda j: GROUPS["loras"](j).lower(),
    "size": _area,
    "settings": lambda j: (j.get("steps") or 0, j.get("cfg") or 0, j.get("sampler") or "", j.get("scheduler") or ""),
    "seed": lambda j: j.get("seed") if isinstance(j.get("seed"), int) else -1,
    "takes": lambda j: j["estimate"] if j["estimate"] is not None else float("inf"),
}


def _text(j: dict) -> str:
    return " ".join(str(x) for x in (j.get("prompt_alias"), j.get("positive"), j.get("model"), GROUPS["loras"](j),
                                     j.get("family_label"), j["source"], j.get("seed")) if x is not None).lower()


def snapshot(c, client: comfy.Client, monitor=None, q: str = "", group: str = "", offset: int = 0, limit: int = 100,
             sort: str = "", desc: bool = False) -> dict:
    """The running job (with progress for ours), a page of the pending ones (in queue order, or by
    group: groups in the order their first job runs), the finished ones, and when each should start.
    Filtering, grouping and paging cover the whole queue."""
    raw_running, raw_pending = client.queue_items()
    raw = {"queue_running": raw_running, "queue_pending": raw_pending}
    running, pending = _items(raw, "queue_running"), _items(raw, "queue_pending")
    unread = len(raw_pending) - len(pending)  # items in a shape we don't know
    shape = repr(raw_pending[0])[:300] if unread and raw_pending else None
    ours = {r[0] for r in c.execute("SELECT prompt_id FROM submissions WHERE status='queued'")}
    finished = learn(c, client, key=(running[0]["id"] if running else None, len(pending)))
    est = Estimator(c)
    nm = live.names(c)  # read once per refresh, so a new name shows at once
    now = time.time()
    clock = now

    def job(it, state):
        s = _what(c, it["id"], it["graph"])
        secs = est.seconds(s["key"])
        return {"id": it["id"], "number": it["number"], "state": state, "ours": it["id"] in ours,
                "source": "ComfyShelf" if it["extra"].get("client_id") == client.client_id or it["id"] in ours else "ComfyUI",
                "estimate": secs, **_public(s, nm)}

    run = None
    if running:
        run = job(running[0], "running")
        t = (monitor.snapshot() if monitor else {}).get("task")
        progress = t if t and t.get("prompt_id") == run["id"] else None  # ours: step progress from the websocket
        _since.setdefault(run["id"], now - (progress["elapsed"] if progress else 0))
        for k in list(_since)[:-50]:
            _since.pop(k)
        run["elapsed"] = now - _since[run["id"]]
        run["progress"] = {"value": progress["value"], "max": progress["max"]} if progress and progress.get("max") else None
        left = run["estimate"] - run["elapsed"] if run["estimate"] else None
        if run["progress"] and run["progress"]["value"] / run["progress"]["max"] > 0.1:  # the steps done so far say better
            frac = run["progress"]["value"] / run["progress"]["max"]
            left = run["elapsed"] * (1 - frac) / frac
        run["left"] = max(0.0, left) if left is not None else None
        clock = clock + run["left"] if run["left"] is not None else None
    # duplicates: a job the same as one ahead of it (it would make the same image again), or one
    # whose image is already in the gallery
    sigs = {it["id"]: _what(c, it["id"], it["graph"])["sig"] for it in running + pending}
    made = _made(c, list(set(sigs.values())))
    first: dict[str, str] = {}
    if run:
        first[sigs[run["id"]]] = run["id"]
    jobs, unknown = [], 0
    for pos, it in enumerate(pending, 1):
        j = job(it, "pending")
        j["pos"] = pos  # its place in the queue, whatever the list's sort or filter
        sig = sigs[it["id"]]
        j["dup_of"] = first.get(sig)
        first.setdefault(sig, it["id"])
        j["made"] = made.get(sig)
        j["starts"] = clock  # None once a job ahead can't be estimated
        clock = clock + j["estimate"] if clock is not None and j["estimate"] is not None else None
        unknown += j["estimate"] is None
        jobs.append(j)
    shown = [j for j in jobs if q.lower() in _text(j)] if q else jobs
    if sort in SORTS:  # stable: queue order among equals
        shown = sorted(shown, key=SORTS[sort], reverse=desc)
    groups = []
    if group in GROUPS:
        first: dict[str, int] = {}
        for i, j in enumerate(shown):
            j["group"] = GROUPS[group](j)
            first.setdefault(j["group"], i)
        shown = sorted(shown, key=lambda j: first[j["group"]])  # stable: the list's order within a group
        by: dict[str, list] = {}
        for j in shown:
            by.setdefault(j["group"], []).append(j)
        groups = [{"key": k, "count": len(js), "ids": [j["id"] for j in js],
                   "seconds": sum(j["estimate"] for j in js) if all(j["estimate"] is not None for j in js) else None} for k, js in by.items()]
    offset = max(0, min(offset, max(0, len(shown) - 1)))
    return {"running": run, "pending": shown[offset:offset + limit], "ids": [j["id"] for j in shown],
            "total": len(jobs), "shown": len(shown), "offset": offset, "limit": limit,
            "groups": groups, "dups": [j["id"] for j in jobs if j["dup_of"] or j["made"]], "repeats": sum(bool(j["dup_of"]) for j in jobs),
            "finished": [_public(f, nm) for f in finished[:100]], "done_at": clock if (run or jobs) else None,
            "unknown": unknown + bool(run and run["left"] is None), "now": now, "unread": unread, "unread_sample": shape,
            "manager": client.manager(), "paused": client.manager_paused()}


def _made(c, sigs: list[str]) -> dict[str, int]:
    """sig -> an image in the gallery made by the same job."""
    out = {}
    for i in range(0, len(sigs), 500):
        chunk = sigs[i:i + 500]
        q = ",".join("?" * len(chunk))
        out |= {r[0]: r[1] for r in c.execute(f"SELECT gen_sig, MAX(id) FROM images WHERE missing=0 AND gen_sig IN ({q}) GROUP BY gen_sig", chunk)}
    return out


# ---------------------------------------------------------------- moving and cancelling
class QueueError(Exception):
    pass


def _numbers(lo: float, hi: float, n: int) -> list[float]:
    return [lo + (hi - lo) * (i + 1) / (n + 1) for i in range(n)]


def move(client: comfy.Client, ids: list[str], to: str, ref: str | None = None) -> dict:
    """Move pending jobs, as one block in the order given (the list's order as seen, sorted or not), to
    the top or bottom, one place up or down, or before/after another job. Up and down go by the
    selected job furthest that way in the queue (the head): the block lands just past the nearest
    job that isn't moving. ComfyUI's queue: each job is taken out and put back with its id, and one
    that started meanwhile is left alone. The Queue Manager's: its own reorder call."""
    pending = _items({"queue_pending": client.queue_items()[1]}, "queue_pending")
    by_id, wanted = {it["id"]: it for it in pending}, set(ids)
    moving = [by_id[i] for i in dict.fromkeys(ids) if i in by_id]  # the given order
    rest = [it for it in pending if it["id"] not in wanted]
    if not moving:
        return {"moved": 0, "skipped": len(ids)}
    if to in ("up", "down"):
        pos = [i for i, it in enumerate(pending) if it["id"] in wanted]
        if to == "up":
            above = [it for it in pending[:pos[0]] if it["id"] not in wanted]
            to, ref = ("before", above[-1]["id"]) if above else ("top", None)  # at the top already: the block gathers there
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
            raise QueueError("that job isn't waiting anymore")
        at = k + (to == "after")
    else:
        raise QueueError(f"can't move to {to!r}")
    if [it["id"] for it in rest[:at] + moving + rest[at:]] == [it["id"] for it in pending]:
        return {"moved": 0, "skipped": len(ids) - len(moving)}  # already there, in that order
    if client.manager():
        return _manager_move(client, moving, rest, at, len(ids), {it["id"]: i for i, it in enumerate(pending)})
    before = rest[at - 1]["number"] if at > 0 else None
    after = rest[at]["number"] if at < len(rest) else None
    if before is None and after is None:
        lo, hi = 0.0, len(moving) + 1.0
    elif before is None:
        lo, hi = after - len(moving) - 1, after
    elif after is None:
        lo, hi = before, before + len(moving) + 1
    else:
        lo, hi = before, after
    numbers = _numbers(lo, hi, len(moving))
    client._req("POST", "/queue", {"delete": [it["id"] for it in moving]})
    client.forget()
    gone_running, still = client.queue()
    done = set()
    for it in moving:  # started meanwhile (or ran already): putting it back would run it twice
        if it["id"] in gone_running or it["id"] in still or client.history(it["id"]):
            continue
        done.add(it["id"])
    errors = []
    for it, n in zip(moving, numbers):
        if it["id"] not in done:
            continue
        body = {"prompt": it["graph"], "prompt_id": it["id"], "number": n, "extra_data": it["extra"]}
        if it["extra"].get("client_id"):
            body["client_id"] = it["extra"]["client_id"]
        try:
            r = client._req("POST", "/prompt", body)
            if r.get("node_errors"):
                errors.append(f"{it['id'][:8]}: {comfy.describe_error(r)}")
        except comfy.ComfyError as e:
            errors.append(f"{it['id'][:8]}: {e}")
    client.forget()
    if errors:
        raise QueueError("ComfyUI didn't take back: " + "; ".join(errors))
    return {"moved": len(done), "skipped": len(moving) - len(done) + len(ids) - len(moving)}


def _db_ids(items: list[dict]) -> list[int]:
    return [it["extra"]["db_id"] for it in items if isinstance(it["extra"].get("db_id"), int)]


def _manager_move(client: comfy.Client, moving: list[dict], rest: list[dict], at: int, asked: int, qpos: dict) -> dict:
    """The Queue Manager moves up to 200 jobs a call, always in their queue order: the first batch goes
    to the place, each next one right after the one before it. In another order (a sorted list), runs
    already in queue order still go together; the rest one at a time."""
    batches: list[list[dict]] = []
    for it in moving:
        b = batches[-1] if batches else None
        if b and len(b) < 200 and qpos[b[-1]["id"]] < qpos[it["id"]]:
            b.append(it)
        else:
            batches.append([it])
    anchor = None
    for k, b in enumerate(batches):
        body = {"ids": _db_ids(b), "route": "queue"}
        if anchor is not None:
            body |= {"target_id": anchor, "position": "after"}
        elif at == 0:
            body["destination"] = "start"
        elif at >= len(rest):
            body["destination"] = "end"
        else:
            body |= {"target_id": _db_ids([rest[at]])[0], "position": "before"}
        try:
            client._req("POST", QM_REORDER, body)
        except comfy.ComfyError as e:
            raise QueueError(f"the Queue Manager didn't move them: {e}") from None
        anchor = body["ids"][-1]
    client.forget()
    return {"moved": len(moving), "skipped": asked - len(moving)}


QM_REORDER, QM_SELECTION = comfy.QM + "/reorder", comfy.QM + "/selection"


def set_paused(client: comfy.Client, paused: bool) -> bool:
    """Pause (the running job finishes; the next doesn't start) or resume: the Queue Manager's. Its state after."""
    if not client.manager():
        raise QueueError("pausing needs the Queue Manager pack (Tools > Node packs)")
    if bool(client.manager_paused()) != paused:
        client._req("GET", comfy.QM + "/toggle?clean_caches=false")
    client.forget()
    return bool(client.manager_paused())


def stop(client: comfy.Client) -> dict:
    """Stop now: pause, stop the running job, and put it back at the top of the queue, to run again on resume."""
    set_paused(client, True)
    running = client.running()
    if not running:
        return {"stopped": None, "requeued": None}
    pid, graph = running
    item = client._item(pid) or []
    extra = dict(item[3]) if len(item) > 3 and isinstance(item[3], dict) else {}
    extra.pop("client_id", None)
    client.interrupt(pid)
    r = client._req("POST", "/prompt", {"prompt": graph, "client_id": client.client_id, "extra_data": extra, "front": True})
    new = (r or {}).get("prompt_id")
    client.forget()
    if new:
        try:
            move(client, [new], "top")
        except (comfy.ComfyError, KeyError, ValueError):
            pass  # queued anyway; at the top where the queue allows it
    return {"stopped": pid, "requeued": new}


def cancel(client: comfy.Client, ids: list[str]) -> dict:
    """Take pending jobs out of the queue; stop the running one if it's among them."""
    running, _ = client.queue()
    pend = [i for i in ids if i not in running]
    if pend and client.manager():  # its own delete, 200 at a time, by its job ids
        items = [it for it in _items({"queue_pending": client.queue_items()[1]}, "queue_pending") if it["id"] in set(pend)]
        db = _db_ids(items)
        for i in range(0, len(db), 200):
            client._req("POST", QM_SELECTION, {"action": "delete", "route": "queue", "ids": db[i:i + 200]})
        client.forget()
        pend = []
    if pend:
        client._req("POST", "/queue", {"delete": pend})
    for i in ids:
        if i in running:
            client.interrupt(i)
    client.forget()
    return {"cancelled": len(ids)}


def name_prompts(c, client: comfy.Client, ids: list[str], alias: str) -> dict:
    """Name the prompts of some jobs before their images exist: a prompt not seen yet is recorded now
    (its full text, from the job), and its images get the name when they arrive."""
    hashes = set()
    for pid in ids:
        try:
            meta = comfymeta.parse_graph(client.graph_of(pid) or {})
        except Exception:  # not a workflow we understand: no prompt to name
            continue
        if meta.get("prompt_hash"):
            db.remember_prompt(c, meta)
            hashes.add(meta["prompt_hash"])
    name = naming.clean_alias(alias)
    c.executemany("UPDATE prompts SET alias=? WHERE hash=?", [(name, h) for h in hashes])
    c.commit()
    return {"prompts": len(hashes), "alias": name}
