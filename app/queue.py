"""The Queue tab over ComfyShelf's own queue (jobqueue.py): each job's settings, the finished ones, and how long
the rest will take.

Estimates come from how long finished jobs took: the same model, size and steps when there are some, else the
model's time per megapixel-step, else everyone's.
"""
from __future__ import annotations

import statistics
import time

from . import comfy, comfymeta, db, families, jobqueue, live, naming, workflow, users
from .anatomy import Anatomy
from .states import ENDED, IMG, JOB

_info: dict[str, dict] = {}  # prompt_id -> what a job is (parsing graphs on every poll is wasteful)


KEPT = 20000  # jobs whose summary is kept: more than most queues hold (fewer, and a long queue was parsed again on every poll)
_waiting = 0  # the jobs waiting at the last look: a queue longer than KEPT keeps all of its own


def _what(c, pid: str, graph: dict | None = None) -> dict:
    """A job's summary (model, prompt, settings...) and what its duration depends on. Its graph is read (from the
    queue, when not given) and parsed the first time only."""
    if pid in _info:
        return _info[pid]
    if graph is None:
        graph = jobqueue.graph_of(c, pid) or {}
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
    if len(_info) > max(KEPT, 2 * _waiting):  # the oldest half goes; never a job still in the queue's list
        for k in list(_info)[:len(_info) // 2]:
            _info.pop(k)
    return s


# ---------------------------------------------------------------- durations and estimates
def finished(c, limit: int = 100, mine: int | None = None) -> list[dict]:
    """The latest finished jobs (newest first), with how long each took; mine: one space's only."""
    out = []
    for r in jobqueue.listed(c, ENDED, mine, limit):
        s = _what(c, r["id"])
        secs = r["finished_at"] - r["started_at"] if r["started_at"] and r["finished_at"] and r["state"] == JOB.DONE else None
        out.append({"id": r["id"], "status": "done" if r["state"] == JOB.DONE else "error", "error": r["error"], "seconds": secs,
                    "finished": r["finished_at"], **{k: v for k, v in s.items() if k not in ("key", "sig")}, "_own": _own(r)})
    return out


def learn(c, pid: str, graph: dict, seconds: float) -> None:
    """A job done: how long it took, for the estimates."""
    k = _what(c, pid, graph)["key"]
    if k["model"] and seconds > 0:
        c.execute("INSERT OR IGNORE INTO durations (prompt_id, model, width, height, steps, seconds, finished) VALUES (?,?,?,?,?,?,?)",
                  (pid, k["model"], k["w"], k["h"], k["steps"], seconds, time.time()))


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
        self._said: dict[tuple, float | None] = {}  # a key's answer, worked out once: a long queue asks the same few thousands of times

    @staticmethod
    def _work(w, h, steps) -> float | None:
        return (w * h / 1e6) * steps if w and h and steps else None

    def seconds(self, key: dict) -> float | None:
        k = (key["model"], key["w"], key["h"], key["steps"])
        if k not in self._said:
            self._said[k] = self._seconds(key)
        return self._said[k]

    def _seconds(self, key: dict) -> float | None:
        same = self.exact.get((key["model"], key["w"], key["h"], key["steps"]))
        if same:
            return statistics.median(same)
        work = self._work(key["w"], key["h"], key["steps"])
        rates = self.rate.get(key["model"]) or self.all
        return statistics.median(rates) * work if work and rates else None


# ---------------------------------------------------------------- the queue
def _own(r, given: dict[str, dict] | None = None) -> dict:
    """A job with its own collection (the canvas's output node, New task, the Attributes window): that names it, over
    its prompt's. given: what the jobs listed give, read for all of them at once."""
    own = given[r["id"]] if given is not None and r["id"] in given else jobqueue.given(db.connect(), r)
    return {"prompt_alias": own["collection"]} if own.get("collection") else {}


def _public(s: dict, names: tuple[dict, dict]) -> dict:
    return live.named({k: v for k, v in s.items() if k not in ("key", "sig")}, *names) | {"steps": s.get("steps")}


GROUPS = {
    "prompt": lambda j: j.get("prompt_alias") or j.get("positive") or "(no prompt)",
    "model": lambda j: j.get("model") or "?",
    "family": lambda j: j.get("family_label") or "?",
    "loras": lambda j: ", ".join(l["name"] for l in j.get("loras") or []) or "no LoRAs",
    "source": lambda j: j["source"],
}


def _area(j: dict) -> tuple[int, int]:
    """Smaller images first; at the same number of pixels, by width (832×1216 before 1216×832), so each size is
    one run of rows rather than mixed with its turned twin."""
    w, _, h = str(j.get("size") or "").partition("×")
    return (int(w) * int(h), int(w)) if w.isdigit() and h.isdigit() else (0, 0)


# the list's order when sorted (the queue's own order doesn't change): None sorts last
SORTS = {
    "prompt": lambda j: (j.get("prompt_alias") or j.get("positive") or "").lower(),
    "model": lambda j: (j.get("model") or "").lower(),
    "loras": lambda j: GROUPS["loras"](j).lower(),
    "size": _area,
    "hash": lambda j: j.get("prompt_hash") or "",
    "steps": lambda j: j.get("steps") or 0,
    "cfg": lambda j: j.get("cfg") or 0,
    "sampler": lambda j: j.get("sampler") or "",
    "scheduler": lambda j: j.get("scheduler") or "",
    "settings": lambda j: (j.get("steps") or 0, j.get("cfg") or 0, j.get("sampler") or "", j.get("scheduler") or ""),
    "seed": lambda j: j.get("seed") if isinstance(j.get("seed"), int) else -1,
    "takes": lambda j: j["estimate"] if j["estimate"] is not None else float("inf"),
}


def _text(j: dict) -> str:
    h = j.get("prompt_hash")  # found with or without the # the gallery copies it with
    return " ".join(str(x) for x in (j.get("prompt_alias"), j.get("positive"), j.get("model"), GROUPS["loras"](j),
                                     j.get("family_label"), j["source"], j.get("seed"), h and f"#{h}") if x is not None).lower()


def _made(c, sigs: list[str]) -> dict[str, int]:
    """sig -> an image in the gallery made by the same job."""
    out = {}
    for i in range(0, len(sigs), 500):
        chunk = sigs[i:i + 500]
        q = ",".join("?" * len(chunk))
        out |= {r[0]: r[1] for r in c.execute(f"SELECT gen_sig, MAX(id) FROM images WHERE missing = {IMG.PRESENT} AND profile=? AND gen_sig IN ({q}) GROUP BY gen_sig", [users.profile_id(), *chunk])}
    return out


def snapshot(c, client: comfy.Client, monitor=None, q: str = "", group: str = "", offset: int = 0, limit: int = 100,
             sort: str = "", desc: bool = False) -> dict:
    """The running job (with its progress), a page of the waiting ones (in queue order, or by group: groups in the
    order their first job runs), the finished ones, and when each should start. Filtering, grouping and paging
    cover the whole queue."""
    from . import users
    jobqueue.tick(c, client)
    # a user sees their own space's jobs and nothing else: not that others wait or run, nor where theirs stand among them
    w0 = users.current()
    only = None if (w0 is None or w0.root) else users.profile_id()
    run_row, pending = next(iter(jobqueue.listed(c, (JOB.RUNNING,), only)), None), jobqueue.listed(c, (JOB.WAITING,), only)
    est = Estimator(c)
    global _waiting
    _waiting = len(pending)
    nm = live.names(c)  # read once per refresh, so a new name shows at once
    now = time.time()
    clock = now
    # the space the request is in (users.py): its own jobs in full; another space's job only takes its place in line
    w = users.current()
    P, root = users.profile_id(), (w.root if w else True)
    spaces = {r["id"]: r["name"] for r in c.execute("SELECT id, name FROM profiles")}
    mine = lambda r: root or r["profile"] == P
    given = jobqueue.given_many(c, [r for r in ([run_row] if run_row else []) + pending if mine(r)])

    def job(r, state):
        s = _what(c, r["id"])
        base = {"id": r["id"], "number": r["position"], "state": state, "ours": True, "source": r["source"] or "ComfyShelf",
                "estimate": est.seconds(s["key"]), "space": spaces.get(r["profile"])}
        if not mine(r):  # another space's job: its place in line, and nothing that names it
            return base | {"id": "other", "other": True}
        return base | _public(s, nm) | _own(r, given)

    run = None
    if run_row:
        run = job(run_row, "running")
        t = (monitor.snapshot() if monitor else {}).get("task")
        progress = t if t and t.get("prompt_id") == run_row["id"] and mine(run_row) else None  # step progress from the websocket
        run["elapsed"] = now - (run_row["started_at"] or now)
        run["progress"] = {"value": progress["value"], "max": progress["max"]} if progress and progress.get("max") else None
        left = run["estimate"] - run["elapsed"] if run["estimate"] else None
        if run["progress"] and run["progress"]["value"] / run["progress"]["max"] > 0.1:  # the steps done so far say better
            frac = run["progress"]["value"] / run["progress"]["max"]
            left = run["elapsed"] * (1 - frac) / frac
        run["left"] = max(0.0, left) if left is not None else None
        clock = clock + run["left"] if run["left"] is not None else None
    # duplicates: a job the same as one ahead of it (it would make the same image again), or one whose image is
    # already in the gallery
    sigs = {r["id"]: _what(c, r["id"])["sig"] for r in ([run_row] if run_row else []) + pending}
    made = _made(c, list(set(sigs.values())))
    first: dict[str, str] = {}
    if run:
        first[sigs[run_row["id"]]] = run["id"]
    jobs, unknown = [], 0
    for pos, r in enumerate(pending, 1):
        j = job(r, "pending")
        j["pos"] = pos  # its place in the queue, whatever the list's sort or filter
        if only is not None:
            j["number"] = pos  # a user's place among their own jobs: never where they stand among everyone's
        sig = sigs[r["id"]]
        j["dup_of"] = first.get(sig)
        first.setdefault(sig, r["id"])
        j["made"] = made.get(sig)
        j["starts"] = clock if only is None else None  # None once a job ahead can't be estimated; a user is not told when (others' jobs decide)
        clock = clock + j["estimate"] if clock is not None and j["estimate"] is not None else None
        unknown += j["estimate"] is None
        jobs.append(j)
    jobs = [j for j in jobs if not j.get("other")]  # another space's: only in the clock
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
            "finished": [_public({k: v for k, v in f.items() if k != "_own"}, nm) | f["_own"] for f in finished(c, mine=None if root else P)], "done_at": clock if (run or jobs) and only is None else None,
            "unknown": unknown + bool(run and run["left"] is None), "now": now, "paused": jobqueue.paused(c) if only is None else False}  # pausing is root's, and root's to know


# ---------------------------------------------------------------- moving, pausing, cancelling (jobqueue does it)
QueueError = jobqueue.QueueError


def move(c, ids: list[str], to: str, ref: str | None = None) -> dict:
    return jobqueue.move(c, ids, to, ref)


def set_paused(c, client: comfy.Client, paused: bool) -> bool:
    jobqueue.set_paused(c, paused)
    if not paused:
        jobqueue.tick(c, client)  # the next job at once
    return paused


def stop(c, client: comfy.Client) -> dict:
    return jobqueue.stop(c, client)


def cancel(c, client: comfy.Client, ids: list[str]) -> dict:
    return jobqueue.cancel(c, client, ids)


def prompts_of(c, ids: list[str]) -> list[str]:
    """The prompts of some jobs, recorded now when not seen yet (their full text, from the job), so a collection
    or tags set on them before their images exist are there when the images arrive. Their hashes."""
    hashes = set()
    for pid in ids:
        try:
            meta = comfymeta.parse_graph(jobqueue.graph_of(c, pid) or {})
        except Exception:  # not a workflow we understand: no prompt to name
            continue
        if meta.get("prompt_hash"):
            db.remember_prompt(c, meta)
            hashes.add(meta["prompt_hash"])
    c.commit()
    return sorted(hashes)


def name_prompts(c, ids: list[str], alias: str) -> dict:
    """Name the prompts of some jobs before their images exist (the name is the collection)."""
    hashes = prompts_of(c, ids)
    name = naming.clean_alias(alias)
    from . import labels
    labels.name_prompts(c, users.profile_id(), hashes, name)
    c.commit()
    return {"prompts": len(hashes), "alias": name}
