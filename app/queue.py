"""The Queue tab over ComfyShelf's own queue (jobqueue.py): each job's settings, the finished ones, and how long
the rest will take.

Estimates come from how long finished jobs took: the same model, size and steps when there are some, else the
model's time per megapixel-step, else everyone's.
"""
from __future__ import annotations

import statistics
import time

from . import db, families, jobqueue, live, matching, workflow, users
from .anatomy import Anatomy
from .states import ENDED, IMG, JOB

# a running job is overdue (the Queue says so) once it has run this many times its estimate, and at least this long
# past it: a stuck engine or card shows itself instead of "~0 s left" for hours
OVERDUE, OVERDUE_MIN_S = 3.0, 300.0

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
    if not s.get("positive"):  # a job that writes text (the prompt helper's): what it writes from
        asked = next((n["inputs"]["prompt"] for n in graph.values() if isinstance(n, dict) and n.get("class_type") in ("TextGenerate", "TextGenerateV2")
                      and isinstance((n.get("inputs") or {}).get("prompt"), str)), None)
        if asked:
            s["positive"] = f"Rewrite: {asked}"
        else:  # a job with no prompt (a template that works on a video, say): the name of its template's box
            s["positive"] = next((n["_meta"]["in"] for n in graph.values() if isinstance(n, dict)
                                  and isinstance(n.get("_meta"), dict) and isinstance(n["_meta"].get("in"), str)), None)
    s["sig"] = workflow.signature(graph)  # the same job: same output
    _info[pid] = s
    if len(_info) > max(KEPT, 2 * _waiting):  # the oldest half goes; never a job still in the queue's list
        for k in list(_info)[:len(_info) // 2]:
            _info.pop(k)
    return s


# ---------------------------------------------------------------- durations and estimates
def _cleared_key(mine: int | None) -> str:
    return "queue.finished_cleared" if mine is None else f"queue.finished_cleared.{int(mine)}"


def clear_finished(c, mine: int | None = None) -> None:
    """The Finished list starts again empty (root's for every space, a user's for theirs). The jobs stay what they
    were: their images keep their job, and its workflow."""
    db.set_setting(c, _cleared_key(mine), time.time())
    c.commit()


def finished(c, limit: int = 100, mine: int | None = None) -> list[dict]:
    """The latest finished jobs (newest first), with how long each took; mine: one space's only. Those that ended
    before the list was last cleared are not in it."""
    out = []
    since = max(float(db.get_setting(c, _cleared_key(None)) or 0), float(db.get_setting(c, _cleared_key(mine)) or 0) if mine is not None else 0)
    for r in jobqueue.listed(c, ENDED, mine, limit):
        if (r["finished_at"] or 0) <= since:
            break  # newest first: the rest ended before too
        s = _what(c, r["id"])
        secs = r["finished_at"] - r["started_at"] if r["started_at"] and r["finished_at"] and r["state"] == JOB.DONE else None
        out.append({"id": r["id"], "status": "done" if r["state"] == JOB.DONE else "error", "error": r["error"], "seconds": secs,
                    "finished": r["finished_at"], **{k: v for k, v in s.items() if k not in ("key", "sig")}})
    return out


def learn(c, pid: str, graph: dict, seconds: float, card: str | None = None) -> None:
    """A job done: how long it took, for the estimates. card: the kind of card that ran it (engines.kind)."""
    k = _what(c, pid, graph)["key"]
    if k["model"] and seconds > 0:
        c.execute("INSERT OR IGNORE INTO durations (prompt_id, model, width, height, steps, seconds, finished, card) VALUES (?,?,?,?,?,?,?,?)",
                  (pid, k["model"], k["w"], k["h"], k["steps"], seconds, time.time(), card))


class Estimator:
    """Seconds a job takes: the median of the same model/size/steps, else the model's (or everyone's)
    median seconds per megapixel-step times this job's."""

    def __init__(self, c, keep: int = 2000, card: str | None = None):
        """card: a kind of card, for the durations of jobs that ran on that kind (none yet: everyone's)."""
        q = "SELECT model, width, height, steps, seconds FROM durations {} ORDER BY finished DESC LIMIT ?"
        rows = c.execute(q.format("WHERE card = ?"), (card, keep)).fetchall() if card else []
        rows = rows or c.execute(q.format(""), (keep,)).fetchall()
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
    # what the column shows (the prompt's collection, else its text), then the prompt itself as the gallery sorts it
    # (its text in natural order, then its hash): one prompt's jobs together under a collection that has several
    "prompt": lambda j: (db.natkey(j.get("prompt_alias") or j.get("positive") or ""), db.natkey((j.get("positive") or "")[:200]), j.get("prompt_hash") or ""),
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
    """Everything a job's row and details say, as one text to search: in any case (also of letters with accents)."""
    h = j.get("prompt_hash")  # found with or without the # the gallery copies it with
    loras = [x for l in j.get("loras") or [] for x in (l.get("name"), l.get("alias"))]
    said = (j.get("prompt_alias"), j.get("positive"), j.get("negative"), j.get("model"), j.get("model_alias"), *loras, j.get("family_label"),
            j.get("sampler"), j.get("scheduler"), j.get("size"), j["source"], j.get("seed"), h and f"#{h}")
    return " ".join(str(x) for x in said if x is not None).casefold()


def found(q: str, j: dict) -> bool:
    """Every word typed is somewhere in what the job says (in any order, like the Tools search; "out/dre" for the
    parts of a name: matching.py)."""
    return matching.matcher(q)(_text(j))


def _made(c, sigs: list[str]) -> dict[str, int]:
    """sig -> an image in the gallery made by the same job."""
    out = {}
    for i in range(0, len(sigs), 500):
        chunk = sigs[i:i + 500]
        q = ",".join("?" * len(chunk))
        out |= {r[0]: r[1] for r in c.execute(f"SELECT gen_sig, MAX(id) FROM images WHERE missing = {IMG.PRESENT} AND profile=? AND gen_sig IN ({q}) GROUP BY gen_sig", [users.profile_id(), *chunk])}
    return out


def snapshot(c, monitor=None, q: str = "", group: str = "", offset: int = 0, limit: int = 100,
             sort: str = "", desc: bool = False) -> dict:
    """The running job (with its progress), a page of the waiting ones (in queue order, or by group: groups in the
    order their first job runs), the finished ones, and when each should start. Filtering, grouping and paging
    cover the whole queue. Read from the database as it is: the queue is moved along by its worker
    (background/queue.py) and by what changes it, never by being looked at."""
    from . import users
    # a user sees their own space's jobs and nothing else: not that others wait or run, nor where theirs stand among them
    w0 = users.current()
    only = None if (w0 is None or w0.root) else users.profile_id()
    run_rows = jobqueue.listed(c, (JOB.RUNNING,), only)  # one for each engine at work, in line order (jobqueue.running_jobs)
    pending = jobqueue.listed(c, (JOB.WAITING,), only)
    est = Estimator(c)
    global _waiting
    _waiting = len(pending)
    nm = live.names(c)  # read once per refresh, so a new name shows at once
    now = time.time()
    from . import engines
    machine = engines.machine.all if engines.machine else []
    n_engines, cards = max(1, len(machine)), {e.id: e.label or f"Card {i + 1}" for i, e in enumerate(machine)}
    cards[engines.SHARED] = engines.EVERY  # a job given every card (speed.py)
    # a side engine's job (side.py): on its card, by the side engine's own number
    sides = {e.id: e for e in (engines.machine.side if engines.machine else [])}
    for sid in sides:
        k = (engines.side_of(sid) or (0, 0))[0]
        cards[sid] = cards.get(machine[k - 1].id) if 0 < k <= len(machine) else sides[sid].label
    # the space the request is in (users.py): its own jobs in full; another space's job only takes its place in line
    w = users.current()
    P, root = users.profile_id(), (w.root if w else True)
    spaces = {r["id"]: r["name"] for r in c.execute("SELECT id, name FROM profiles")}
    mine = lambda r: root or r["profile"] == P

    by_kind: dict[str, Estimator] = {}

    def est_of(r, state) -> Estimator:
        """A running job on a machine with different cards: its own kind of card's durations. Otherwise everyone's
        (which card a waiting job gets is not known yet)."""
        k = engines.kind(r["engine"]) if state == "running" and engines.mixed() else None
        if k and k not in by_kind:
            by_kind[k] = Estimator(c, card=k)
        return by_kind[k] if k else est

    # what a waiting job says (its prompt, model, settings) is written out for the page shown only, unless the search,
    # the sort or the grouping reads it of every job: at 5,000 jobs that is most of a refresh's work
    every = bool(q.strip()) or (sort in SORTS and sort != "takes") or group in GROUPS

    def job(r, state, described=True):
        s = _what(c, r["id"])
        base = {"id": r["id"], "number": r["position"], "state": state, "ours": True, "source": r["source"] or "ComfyShelf",
                "estimate": est_of(r, state).seconds(s["key"]), "space": spaces.get(r["profile"])}
        if not mine(r):  # another space's job: its place in line, and nothing that names it
            return base | {"id": "other", "other": True}
        return base | _public(s, nm) if described else base

    runs, free_at = [], []  # free_at: when each engine at work is free again (None: not known)
    for run_row in run_rows:
        run = job(run_row, "running")
        t = (monitor.snapshot(run_row["id"]) if monitor else {}).get("task")  # its engine's
        progress = t if t and t.get("prompt_id") == run_row["id"] and mine(run_row) else None  # step progress from the websocket
        run["elapsed"] = now - (run_row["started_at"] or now)
        run["progress"] = {"value": progress["value"], "max": progress["max"]} if progress and progress.get("max") else None
        left = run["estimate"] - run["elapsed"] if run["estimate"] else None
        if run["progress"] and run["progress"]["value"] / run["progress"]["max"] > 0.1:  # the steps done so far say better
            frac = run["progress"]["value"] / run["progress"]["max"]
            left = run["elapsed"] * (1 - frac) / frac
        if left is not None and left < 0 and not run["progress"]:  # past its estimate, with no steps to say how far: not known
            left = None
        run["left"] = max(0.0, left) if left is not None else None
        # what it is doing now (Sampling, VAE decode...), and whether it has run far longer than jobs like it do
        run["stage"] = live.stage_of(c, run_row["id"], t["node"]) if t and mine(run_row) else None
        run["overdue"] = bool(run["estimate"]) and run["elapsed"] > max(OVERDUE * run["estimate"], run["estimate"] + OVERDUE_MIN_S)
        if root and (n_engines > 1 or run_row["engine"] in sides):
            run["card"] = cards.get(run_row["engine"])  # which card runs it: root's to know
            if run_row["engine"] in sides:
                run["side"] = f"Side {engines.side_of(run_row['engine'])[1]}"  # which of the card's side engines
        if mine(run_row):
            run["why"] = run_row["why"]  # taken ahead of others: why (its own space's to know; nothing of another's job is in it)
        free_at.append(now + run["left"] if run["left"] is not None else None)
        runs.append(run)
    # when each waiting job starts: the engines take them in turn, each as it is free (one engine: one after the other)
    free: list[float | None] = (free_at + [now] * n_engines)[:max(n_engines, len(free_at))]
    # duplicates: a job the same as one ahead of it (it would make the same image again), or one whose image is
    # already in the gallery
    sigs = {r["id"]: _what(c, r["id"])["sig"] for r in run_rows + pending}
    made = _made(c, list(set(sigs.values())))
    first: dict[str, str] = {}
    for run_row, run in zip(run_rows, runs):
        first.setdefault(sigs[run_row["id"]], run["id"])
    jobs, unknown = [], 0
    for pos, r in enumerate(pending, 1):
        j = job(r, "pending", every)
        j["pos"] = pos  # its place in the queue, whatever the list's sort or filter
        if root and n_engines > 1 and r["pin"]:
            j["pin"], j["card"] = r["pin"], cards.get(r["pin"])  # root said which card runs it
        if only is not None:
            j["number"] = pos  # a user's place among their own jobs: never where they stand among everyone's
        sig = sigs[r["id"]]
        j["dup_of"] = first.get(sig)
        first.setdefault(sig, r["id"])
        j["made"] = made.get(sig)
        # the engine free first takes it; with an engine whose job can't be estimated, which one that is isn't known
        k = free.index(None) if None in free else min(range(len(free)), key=lambda i: free[i])
        clock = free[k]
        j["starts"] = clock if only is None else None  # None once a job ahead can't be estimated; a user is not told when (others' jobs decide)
        free[k] = clock + j["estimate"] if clock is not None and j["estimate"] is not None else None
        unknown += j["estimate"] is None
        jobs.append(j)
    jobs = [j for j in jobs if not j.get("other")]  # another space's: only in the clock
    hit = matching.matcher(q)  # compiled once for every job
    shown = [j for j in jobs if hit(_text(j))] if q.strip() else jobs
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
    if not every:
        for j in shown[offset:offset + limit]:
            j |= _public(_what(c, j["id"]), nm)
    clock = max(free) if all(f is not None for f in free) else None  # when the last engine is done
    return {"running": runs, "pending": shown[offset:offset + limit], "ids": [j["id"] for j in shown],
            "total": len(jobs), "shown": len(shown), "offset": offset, "limit": limit,
            "groups": groups, "dups": [j["id"] for j in jobs if j["dup_of"] or j["made"]], "repeats": sum(bool(j["dup_of"]) for j in jobs),
            "finished": [_public(f, nm) for f in finished(c, mine=None if root else P)], "done_at": clock if (runs or jobs) and only is None else None,
            "unknown": unknown + sum(r["left"] is None for r in runs), "now": now, "paused": jobqueue.paused(c) if only is None else False}  # pausing is root's, and root's to know


# ---------------------------------------------------------------- moving, pausing, cancelling (jobqueue does it)
QueueError = jobqueue.QueueError
