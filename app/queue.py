"""The Queue tab over ComfyShelf's own queue (jobqueue.py): each job's settings, the finished ones, and how long
the rest will take.

Estimates come from how long finished jobs took: the same model, size and steps when there are some, else the
model's time per megapixel-step, else everyone's.
"""
from __future__ import annotations

import json
import statistics
import time

from . import db, families, jobqueue, live, matching, workflow, users
from .anatomy import Anatomy
from .states import ACTIVE, ENDED, IMG, JOB, sql_in

# a running job is overdue (the Queue says so) once it has run this many times its estimate, and at least this long
# past it: a stuck engine or card shows itself instead of "~0 s left" for hours
OVERDUE, OVERDUE_MIN_S = 3.0, 300.0

_labels: dict[str, str] = {}  # engine id -> its card's name as last read (engines.machine)
_sums: dict[tuple, object] = {}  # the database's sums over the queue (snapshot), by what the queue was when they were read
_info: dict[str, dict] = {}  # job id -> its summary: read from its queue row (or its graph) once per server run

KEPT = 2000  # summaries kept in memory (the rest are read from job_info when asked for): a page's and the running jobs', many times over. 20,000 held 63 MB
_waiting = 0  # the jobs waiting at the last look
_read_after: tuple = (None, None)  # (the database, the place in line the background reading has reached)
_read_upto: tuple = ()  # (the database, the queue's last row) when every job in line had been read: none newer, nothing to read
DESCRIBE_AT_ONCE = 300
NEWEST = 2000  # how far back from the last job queued a round looks for unread ones first
AT_A_LOOK = 40  # jobs read by a request that looks at the queue (a few tens of milliseconds); the rest by background/describe.py
EVERY_AT_ONCE = 3000  # jobs not read yet that a search, sort or grouping reads itself; the rest are listed unread
# a job not read yet: listed by its place in line, with nothing to say what it is until the background reads it
UNREAD = {"key": {"model": None, "w": None, "h": None, "steps": None}, "sig": None}


def _parse(graph: dict) -> dict:
    """A job's summary (model, prompt, settings...) and what its duration depends on, from its graph."""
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
    return s


def _keep(pid: str, s: dict) -> dict:
    _info[pid] = s
    if len(_info) > KEPT:  # the oldest half goes
        for k in list(_info)[:len(_info) // 2]:
            _info.pop(k)
    return s


def _what(c, pid: str, graph: dict | None = None) -> dict:
    """A job's summary: kept in memory, else read from its queue row, else from its graph (from the queue, when not
    given)."""
    if pid in _info:
        return _info[pid]
    r = c.execute("SELECT summary FROM job_info WHERE id = ?", (pid,)).fetchone()
    if r:
        return _keep(pid, json.loads(r[0]))
    return _keep(pid, _parse(graph if graph is not None else jobqueue.graph_of(c, pid) or {}))


def describe(c, limit: int | None = DESCRIBE_AT_ONCE, ids: list[str] | None = None) -> int:
    """What the jobs in line are, read from their graphs and kept in job_info (a small row each: the queue's own rows,
    which hold the workflows, are never written again): those not read yet, first in line first (or these ones). A
    job's graph never changes, so each is read once. Kept: its summary for the Queue, what its time depends on, and
    what its image will have (its card in the gallery while it waits: waiting.py). How many were read."""
    global _read_upto, _read_after
    from . import placeholders
    # (row numbers are used again once the queue is emptied: when the last job was queued tells those apart)
    last = (db._path, c.execute("SELECT MAX(rowid) FROM queue").fetchone()[0] or 0,
            c.execute(f"SELECT MAX(created_at) FROM queue INDEXED BY ix_queue_waiting WHERE state IN {sql_in(ACTIVE)}").fetchone()[0])
    if not ids and last == _read_upto:  # no job came since all were read
        return 0
    unread = "NOT EXISTS (SELECT 1 FROM job_info j WHERE j.id = q.id)"
    if ids:
        ids = ids[:EVERY_AT_ONCE]
        read = set()
        for at in range(0, len(ids), 500):  # which of them are read, by their ids alone (not by walking the line)
            part = ids[at:at + 500]
            read |= {r[0] for r in c.execute(f"SELECT id FROM job_info WHERE id IN ({','.join('?' * len(part))})", part)}
        found = [i for i in ids if i not in read]
        if not found:
            return 0
    else:
        # which jobs, from the indexes alone (no workflow is read to choose them): the running ones, then the waiting
        # ones in line from where the last round stopped; nothing there: once from the start (a job moved to the front)
        n = limit or -1
        found = [r[0] for r in c.execute(f"SELECT q.id FROM queue q WHERE q.state = '{JOB.RUNNING}' AND {unread}")]
        # the jobs just queued first (the last rows): they are what is being looked at, wherever they stand in line
        found += [r[0] for r in c.execute(f"""SELECT q.id FROM queue q WHERE q.rowid > ? AND q.state = '{JOB.WAITING}' AND {unread}
                                              ORDER BY q.rowid DESC LIMIT ?""", (last[1] - NEWEST, n if n > 0 else NEWEST))]
        n = max(1, n - len(found)) if n > 0 else n  # (never 0 or less: to SQLite a negative LIMIT is no limit, the whole line)
        after = _read_after[1] if _read_after[0] == db._path else None
        line = f"SELECT q.id, q.position FROM queue q INDEXED BY ix_queue_line WHERE q.state = '{JOB.WAITING}' AND {unread}"
        rows = c.execute(f"{line} AND q.position >= ? ORDER BY q.position LIMIT ?", (after, n)).fetchall() if after is not None else []
        if rows:
            _read_after = (db._path, rows[-1][1])
        if n < 0 or len(rows) < n:  # the end of the line reached: the jobs ahead of there that were not read (moved to the front, queued there)
            got = {r[0] for r in rows}
            rows += [r for r in c.execute(f"{line} ORDER BY q.position LIMIT ?", (n if n < 0 else n - len(rows) + len(got),)).fetchall() if r[0] not in got]
            rows = rows if n < 0 else rows[:n]
        found = list(dict.fromkeys(found + [r[0] for r in rows]))
    rows = []
    for at in range(0, len(found), 500):  # their workflows: these jobs' alone
        part = found[at:at + 500]
        rows += c.execute(f"""SELECT q.rowid AS card, q.id, q.graph, q.extra, q.created_at, q.profile, q.source, {placeholders.SIG},
                              {jobqueue.MAKES_CARD} AS makes_card FROM queue q WHERE q.id IN ({','.join('?' * len(part))})""", part).fetchall()
    if not rows:
        if not ids:
            _read_upto = last
        return 0
    out = []
    for r in rows:
        pid = r["id"]
        info = _info.get(pid) or _keep(pid, _parse(json.loads(r["graph"])))
        k = info["key"]
        try:
            image = {x: v for x, v in placeholders.values(r)[0].items() if x != "graph_json"} if r["makes_card"] else None
        except Exception:  # noqa: BLE001 - a workflow we don't understand: its card shows without its settings
            image = None
        out.append((pid, json.dumps(info), info["sig"], k["model"], k["w"], k["h"], k["steps"], json.dumps(image) if image else None))
    c.executemany("INSERT OR REPLACE INTO job_info (id, summary, job_sig, k_model, k_w, k_h, k_steps, as_image) VALUES (?, ?, ?, ?, ?, ?, ?, ?)", out)
    c.commit()
    return len(rows)


def forget(c) -> int:
    """What was kept of jobs the queue no longer holds (job_info). They go with their jobs (jobqueue._trim): this is for
    one read while its job was being trimmed. The last ended jobs keep theirs, for the Finished list."""
    n = c.execute("DELETE FROM job_info WHERE id NOT IN (SELECT id FROM queue)").rowcount
    c.commit()
    return n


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


_est: tuple = ()  # (the database, the durations' last row, the Estimator made of them): made again when a job's time is learned


def _estimator(c) -> "Estimator":
    """Everyone's Estimator, kept between requests: the same until another job's duration is written."""
    global _est
    key = (db._path, c.execute("SELECT MAX(rowid) FROM durations").fetchone()[0])
    if _est[:2] != key:
        _est = (*key, Estimator(c))
    return _est[2]


class RawIds(str):
    """Job ids as the JSON list the database made of them: sent as it is."""


def _fill(free: list[float], work: float) -> list[float]:
    """When each engine is free once this much work (seconds) is shared among them, each taking the next job as it is
    free: the engines free first take jobs until all are busy to the same time (one engine: its time plus the work)."""
    f = sorted(free)
    for k in range(len(f), 0, -1):  # the k engines free first share the work, up to a level none of them is past
        level = (sum(f[:k]) + work) / k
        if level >= f[k - 1]:
            return [level] * k + f[k:]
    return f


def _dups(c, only: int | None, profile: int, ids: bool = False):
    """The waiting jobs that make an image again: the same as a job ahead in line (or running), or one whose image is
    already in the space's gallery: (repeats, all of them), or their ids. Of the jobs read so far (describe)."""
    mine = "" if only is None else f" AND q.profile = {int(only)}"
    made = f"EXISTS (SELECT 1 FROM images i WHERE i.gen_sig = {{}} AND i.missing = {IMG.PRESENT} AND i.profile = {int(profile)})"
    if ids:
        sql = f"""WITH a AS (SELECT q.id, q.state, j.job_sig, ROW_NUMBER() OVER (PARTITION BY j.job_sig ORDER BY q.state = '{JOB.RUNNING}' DESC, q.position, q.created_at) AS n
                             FROM queue q JOIN job_info j INDEXED BY ix_job_info_key ON j.id = q.id WHERE q.state IN {sql_in(ACTIVE)}{mine} AND j.job_sig IS NOT NULL)
                  SELECT id FROM a WHERE state = '{JOB.WAITING}' AND (n > 1 OR {made.format("a.job_sig")})"""
        return [r[0] for r in c.execute(sql)]
    # a job repeats one ahead unless it is the first of its kind: as many repeats as jobs, less one per kind (a kind
    # with a job running: none less). The first of a kind whose image is made is a duplicate too. One statement: the
    # queue as it is at one moment (read in steps, a job that started between them counted as its own repeat)
    running = f"SELECT i.job_sig FROM queue r JOIN job_info i ON i.id = r.id WHERE r.state = '{JOB.RUNNING}'{mine.replace('q.', 'r.')} AND i.job_sig IS NOT NULL"
    r = c.execute(f"""WITH w AS (SELECT j.job_sig AS s, COUNT(*) AS n FROM queue q JOIN job_info j INDEXED BY ix_job_info_key ON j.id = q.id
                                 WHERE q.state = '{JOB.WAITING}'{mine} AND j.job_sig IS NOT NULL GROUP BY j.job_sig),
                           k AS (SELECT n, s NOT IN ({running}) AS leads, s FROM w)
                      SELECT TOTAL(n - leads), TOTAL(n - leads + (leads AND {made.format('k.s')})) FROM k""").fetchone()
    return max(0, int(r[0])), max(0, int(r[1]))


def _whole(c, profile: int) -> tuple[list[tuple], tuple[int, int]]:
    """Every space's waiting jobs summed (root's view): how many there are of each model, size and steps (counts), and
    the duplicates (_dups). The same numbers as those two, from job_info alone: joined to the queue, each sum walked
    every waiting job's row (half a second for a hundred thousand, at every job that started or ended). job_info
    holds the jobs in line and the last ended ones (jobqueue._trim), so the few that do not wait are taken off."""
    waiting = c.execute(f"SELECT COUNT(*) FROM queue WHERE state = '{JOB.WAITING}'").fetchone()[0]
    by = {tuple(r)[:4]: r[4] for r in c.execute("SELECT k_model, k_w, k_h, k_steps, COUNT(*) FROM job_info INDEXED BY ix_job_info_k GROUP BY 1, 2, 3, 4")}
    others = c.execute(f"""SELECT q.state, j.k_model, j.k_w, j.k_h, j.k_steps, j.job_sig FROM queue q JOIN job_info j ON j.id = q.id
                           WHERE q.state <> '{JOB.WAITING}'""").fetchall()
    for r in others:
        by[tuple(r)[1:5]] -= 1
    groups = [(*k, n) for k, n in by.items() if n > 0]
    groups.append((None, None, None, None, max(0, waiting - sum(g[4] for g in groups))))  # not read yet
    # duplicates: of each kind, the waiting jobs less the one that leads (none leads while one of the kind runs)
    less: dict[str, int] = {}
    running = set()
    for r in others:
        if r["job_sig"]:
            less[r["job_sig"]] = less.get(r["job_sig"], 0) + 1
            if r["state"] == JOB.RUNNING:
                running.add(r["job_sig"])
    kinds = dict(c.execute("SELECT job_sig, COUNT(*) FROM job_info INDEXED BY ix_job_info_sig WHERE job_sig IS NOT NULL GROUP BY job_sig HAVING COUNT(*) > 1").fetchall())
    for sig in less:
        kinds.setdefault(sig, 1)
    repeats = 0
    for sig, n in kinds.items():
        n -= less.get(sig, 0)
        if n > 0:
            repeats += n - (0 if sig in running else 1)
    # the first of a kind whose image is made: a kind with a job waiting, none running, and its image in the gallery
    made = [r[0] for r in c.execute(f"""SELECT DISTINCT j.job_sig FROM job_info j INDEXED BY ix_job_info_sig WHERE j.job_sig IS NOT NULL
                                        AND EXISTS (SELECT 1 FROM images i WHERE i.gen_sig = j.job_sig AND i.missing = {IMG.PRESENT} AND i.profile = {int(profile)})""")]
    lead_made = sum(1 for x in made if x not in running and kinds.get(x, 1) - less.get(x, 0) > 0)
    return groups, (max(0, repeats), max(0, repeats + lead_made))


def snapshot(c, monitor=None, q: str = "", group: str = "", offset: int = 0, limit: int = 100,
             sort: str = "", desc: bool = False, ids_of: str | None = None, light: bool = False):
    """The running job (with its progress), a page of the waiting ones (in queue order, or by group: groups in the
    order their first job runs), the finished ones, and when each should start. Filtering, grouping and paging
    cover the whole queue. Read from the database as it is: the queue is moved along by its worker
    (background/queue.py) and by what changes it, never by being looked at.
    In queue order, the page's jobs alone are read; the counts and times are the database's sums over every job's
    summary (describe). A search, a sort or a grouping reads every job's summary.
    ids_of: the ids of the jobs listed (every page), instead: "" all of them, else one group's.
    light: what the tab shows first, alone: the running jobs and the page. The sums over the whole queue (time left,
    duplicates) and the finished jobs are left out (0, None, []): asked for beside it (totals, finished_jobs)."""
    from . import users
    # a user sees their own space's jobs and nothing else: not that others wait or run, nor where theirs stand among them
    w0 = users.current()
    only = None if (w0 is None or w0.root) else users.profile_id()
    mine_sql = "" if only is None else f" AND q.profile = {int(only)}"
    waiting_sql = f"q.state = '{JOB.WAITING}'{mine_sql}"
    every = bool(q.strip()) or sort in SORTS or group in GROUPS
    if ids_of is not None and not every:  # the queue's own order: the ids alone, from the index
        # as one value (a JSON list made by the database): fetched a row at a time, a hundred thousand ids took a minute
        # whenever another thread was busy (each row gives the turn away)
        return RawIds(c.execute(f"SELECT json_group_array(id) FROM (SELECT q.id FROM queue q WHERE {waiting_sql} ORDER BY q.position, q.created_at)").fetchone()[0])
    run_rows = jobqueue.listed(c, (JOB.RUNNING,), only)  # one for each engine at work, in line order (jobqueue.running_jobs)
    est = _estimator(c)
    global _waiting
    _waiting = c.execute(f"SELECT COUNT(*) FROM queue q WHERE {waiting_sql}").fetchone()[0]
    nm = live.names(c)  # read once per refresh, so a new name shows at once
    now = time.time()
    from . import engines
    machine = engines.machine.all if engines.machine else []
    for e in machine:  # a card's name as last known: one that stops answering keeps it (its jobs are shown under one name)
        if e.label:
            _labels[e.id] = e.label
    n_engines, cards = max(1, len(machine)), {e.id: _labels.get(e.id) or f"Card {i + 1}" for i, e in enumerate(machine)}
    card_of = {e.id: e.id for e in machine}  # each engine's card, by the card's own engine
    cards[engines.SHARED] = engines.EVERY  # a job given every card (speed.py)
    # a side engine's job (side.py): on its card, by the side engine's own number
    sides = {e.id: e for e in (engines.machine.side if engines.machine else [])}
    for sid in sides:
        k = (engines.side_of(sid) or (0, 0))[0]
        cards[sid] = cards.get(machine[k - 1].id) if 0 < k <= len(machine) else sides[sid].label
        card_of[sid] = machine[k - 1].id if 0 < k <= len(machine) else sid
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

    def job(r, state, s=None, described=True):
        s = s or _what(c, r["id"])
        base = {"id": r["id"], "number": r["position"], "state": state, "ours": True, "source": r["source"] or "ComfyShelf",
                "estimate": est_of(r, state).seconds(s["key"]), "space": spaces.get(r["profile"])}
        if not mine(r):  # another space's job: its place in line, and nothing that names it
            return base | {"id": "other", "other": True}
        if state == "pending" and r["why"]:
            base["waits"] = r["why"]  # why it is not started though it is its turn (the machine's memory, a model coming back from the archive)
        return base | _public(s, nm) if described else base

    runs, free_at = [], []  # free_at: when each engine at work is free again (None: not known)
    for run_row in ([] if ids_of is not None else run_rows):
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
        run["stopping"] = run_row["id"] in jobqueue.stopping  # cancelled: its engine is letting go of it
        run["overdue"] = not run["stopping"] and bool(run["estimate"]) and run["elapsed"] > max(OVERDUE * run["estimate"], run["estimate"] + OVERDUE_MIN_S)
        if root and (n_engines > 1 or run_row["engine"] in sides):
            run["card"] = cards.get(run_row["engine"])  # which card runs it: root's to know
            run["card_id"] = card_of.get(run_row["engine"], run_row["engine"])  # the same card whatever it is called
            if run_row["engine"] in sides:
                run["side"] = f"Side {engines.side_of(run_row['engine'])[1]}"  # which of the card's side engines
        if mine(run_row):
            run["why"] = run_row["why"]  # taken ahead of others: why (its own space's to know; nothing of another's job is in it)
            again = jobqueue._lost.get(run_row["id"], 0) + int(run_row["retried"] or 0)
            if again:
                run["tries"] = again + 1  # run again after its engine stopped under it, or it ran out of the card's memory: said, not silent
        free_at.append(now + run["left"] if run["left"] is not None else None)
        runs.append(run)
    # when each waiting job starts: the engines take them in turn, each as it is free (one engine: one after the other)
    free: list[float | None] = (free_at + [now] * n_engines)[:max(n_engines, len(free_at))]
    base = {"running": runs, "finished": [] if light else [_public(f, nm) for f in finished(c, mine=None if root else P)], "now": now,
            "paused": jobqueue.paused(c) if only is None else False}  # pausing is root's, and root's to know

    mark = (db._path, only, *c.execute(f"""SELECT COUNT(*), TOTAL(rowid), TOTAL(CASE WHEN state = '{JOB.RUNNING}' THEN rowid END), TOTAL(position), MAX(created_at) FROM queue
                                           INDEXED BY ix_queue_waiting WHERE state IN {sql_in(ACTIVE)}""").fetchone(),
            c.execute("SELECT MAX(rowid) FROM job_info").fetchone()[0], c.execute("SELECT MAX(id) FROM images").fetchone()[0])

    def whole() -> None:
        """Root's sums over the whole queue, both read at once (_whole)."""
        if len(_sums) > 16:
            _sums.clear()
        _sums[(mark, None)], _sums[(mark, "dups", P)] = _whole(c, P)

    def counts(ahead: int | None) -> list[tuple]:
        """How many waiting jobs there are of each model, size and steps (the first `ahead` only): the database's
        sums, kept until the queue changes (a refresh between two changes reads nothing)."""
        k = (mark, ahead)
        if k not in _sums and ahead is None and only is None:
            whole()
        if k not in _sums:
            line = f"SELECT q.id FROM queue q WHERE {waiting_sql}" + (f" ORDER BY q.position, q.created_at LIMIT {int(ahead)}" if ahead is not None else "")
            if len(_sums) > 16:
                _sums.clear()
            _sums[k] = c.execute(f"""SELECT j.k_model, j.k_w, j.k_h, j.k_steps, COUNT(*) FROM ({line}) l
                                     LEFT JOIN job_info j INDEXED BY ix_job_info_key ON j.id = l.id GROUP BY 1, 2, 3, 4""").fetchall()
        return _sums[k]

    def work(ahead: int | None = None) -> tuple[float, int]:
        """The seconds the waiting jobs take (the first `ahead` of them only), and how many of them can't be told."""
        secs, unknown = 0.0, 0
        for m, wd, ht, st, n in counts(ahead):
            e = est.seconds({"model": m, "w": wd, "h": ht, "steps": st}) if m else None
            if e is None:
                unknown += n
            else:
                secs += e * n
        return secs, unknown

    if not every:  # the queue's own order: one page, read alone
        total = _waiting
        offset = max(0, min(offset, max(0, total - 1)))
        page = [dict(r) for r in c.execute(f"""SELECT {', '.join('q.' + x.strip() for x in jobqueue.LIGHT.split(','))} FROM queue q
                                                WHERE {waiting_sql} ORDER BY q.position, q.created_at LIMIT ? OFFSET ?""", (limit, offset))]
        describe(c, None, [r["id"] for r in page])  # a page far down the line, read before the background got there
        all_secs, all_unknown = (0.0, 0) if light else work()
        ahead_secs, ahead_unknown = work(offset) if offset else (0.0, 0)
        known = None not in free
        clock = _fill(free, ahead_secs) if known and not ahead_unknown else [None] * len(free)  # type: ignore[arg-type]
        sigs = {r["id"]: _what(c, r["id"])["sig"] for r in page}
        made = _made(c, list(set(sigs.values())))
        first: dict[str, str] = {}
        for sig in set(sigs.values()):
            f = c.execute(f"""SELECT q.id FROM job_info j JOIN queue q ON q.id = j.id WHERE j.job_sig = ? AND q.state IN {sql_in(ACTIVE)}{mine_sql}
                              ORDER BY q.state = '{JOB.RUNNING}' DESC, q.position, q.created_at LIMIT 1""", (sig,)).fetchone()
            if f:
                first[sig] = f[0]
        jobs = []
        for pos, r in enumerate(page, offset + 1):
            j = job(r, "pending")
            j["pos"] = pos
            if root and n_engines > 1 and r["pin"]:
                j["pin"], j["card"] = r["pin"], cards.get(r["pin"])
            if only is not None:
                j["number"] = pos
            sig = sigs[r["id"]]
            j["dup_of"] = first.get(sig) if first.get(sig) != r["id"] else None
            j["made"] = made.get(sig)
            k = clock.index(None) if None in clock else min(range(len(clock)), key=lambda i: clock[i])
            j["starts"] = clock[k] if only is None else None
            clock[k] = clock[k] + j["estimate"] if clock[k] is not None and j["estimate"] is not None else None
            jobs.append(j)
        if light:
            repeats, dups = 0, 0
        else:
            if (mark, "dups", P) not in _sums and only is None:
                whole()
            if (mark, "dups", P) not in _sums:
                _sums[(mark, "dups", P)] = _dups(c, only, P)
            repeats, dups = _sums[(mark, "dups", P)]
        done = _fill(free, all_secs) if known and not all_unknown and not light else None  # type: ignore[arg-type]
        return base | {"pending": jobs, "total": total, "shown": total, "offset": offset, "limit": limit, "groups": [],
                       "dups": dups, "repeats": repeats, "done_at": max(done) if done and (runs or total) and only is None else None,
                       "unknown": all_unknown + sum(r["left"] is None for r in runs)}

    # a search, a sort or a grouping: every job's summary, read from the queue at once (those not read yet: by their
    # graphs, as the background would)
    pending = jobqueue.listed(c, (JOB.WAITING,), only)
    # (held here for this answer, not in the memory kept between answers: a long queue's would not fit)
    loaded: dict[str, dict] = {r["id"]: _info[r["id"]] for r in pending if r["id"] in _info}
    unread = [r["id"] for r in pending if r["id"] not in loaded]
    describe(c, EVERY_AT_ONCE, unread)
    for i in range(0, len(unread), 500):
        part = unread[i:i + 500]
        for pid, info in c.execute(f"SELECT id, summary FROM job_info WHERE id IN ({','.join('?' * len(part))})", part):
            loaded[pid] = json.loads(info)
    infos = {r["id"]: loaded.get(r["id"]) or (_what(c, r["id"]) if r in run_rows else UNREAD) for r in run_rows + pending}
    sigs = {k: v["sig"] for k, v in infos.items()}
    made = _made(c, list(set(sigs.values())))
    first: dict[str, str] = {}
    for run_row, run in zip(run_rows, runs):
        first.setdefault(sigs[run_row["id"]], run["id"])
    jobs, unknown = [], 0
    for pos, r in enumerate(pending, 1):
        j = job(r, "pending", infos[r["id"]])
        j["pos"] = pos  # its place in the queue, whatever the list's sort or filter
        if root and n_engines > 1 and r["pin"]:
            j["pin"], j["card"] = r["pin"], cards.get(r["pin"])  # root said which card runs it
        if only is not None:
            j["number"] = pos  # a user's place among their own jobs: never where they stand among everyone's
        sig = sigs[r["id"]]
        j["dup_of"] = first.get(sig) if sig else None
        if sig:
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
        first_at: dict[str, int] = {}
        for i, j in enumerate(shown):
            j["group"] = GROUPS[group](j)
            first_at.setdefault(j["group"], i)
        shown = sorted(shown, key=lambda j: first_at[j["group"]])  # stable: the list's order within a group
        by: dict[str, list] = {}
        for j in shown:
            by.setdefault(j["group"], []).append(j)
        groups = [{"key": k, "count": len(js), "seconds": sum(j["estimate"] for j in js) if all(j["estimate"] is not None for j in js) else None}
                  for k, js in by.items()]
    if ids_of is not None:
        return [j["id"] for j in shown if not ids_of or j.get("group") == ids_of]
    offset = max(0, min(offset, max(0, len(shown) - 1)))
    clock = max(free) if all(f is not None for f in free) else None  # when the last engine is done
    return base | {"pending": shown[offset:offset + limit], "total": len(jobs), "shown": len(shown), "offset": offset, "limit": limit,
                   "groups": groups, "dups": sum(bool(j["dup_of"] or j["made"]) for j in jobs), "repeats": sum(bool(j["dup_of"]) for j in jobs),
                   "done_at": clock if (runs or jobs) and only is None else None, "unknown": unknown + sum(r["left"] is None for r in runs)}


def totals(c, monitor=None) -> dict:
    """The sums over the whole queue: when it will be done, how many jobs can't be estimated, the duplicates."""
    s = snapshot(c, monitor, limit=1)
    return {k: s[k] for k in ("total", "dups", "repeats", "done_at", "unknown", "now")}


def finished_jobs(c) -> list[dict]:
    """The latest finished jobs of the request's space (root: everyone's), as the Queue lists them."""
    from . import users
    w = users.current()
    return [_public(f, live.names(c)) for f in finished(c, mine=None if (w is None or w.root) else users.profile_id())]


# ---------------------------------------------------------------- moving, pausing, cancelling (jobqueue does it)
QueueError = jobqueue.QueueError
