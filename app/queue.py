"""The Queue tab over ComfyShelf's own queue (jobqueue.py): each job's settings, the finished ones, and how long
the rest will take.

Estimates come from how long finished jobs took: the same model, size and steps when there are some, else the
model's time per megapixel-step, else everyone's.
"""
from __future__ import annotations

import json
import statistics
import time

from . import care, db, events, families, jobdims, jobqueue, live, matching, workflow, users
from .anatomy import Anatomy
from .states import ACTIVE, ENDED, IMG, JOB, sql_in

# a running job is overdue (the Queue says so) once it has run this many times its estimate, and at least this long
# past it: a stuck engine or card shows itself instead of "~0 s left" for hours
OVERDUE, OVERDUE_MIN_S = 3.0, 300.0

_labels: dict[str, str] = {}  # engine id -> its card's name as last read (engines.machine)
_read = events.throttled("jobs.read", 3.0)  # jobs just read: the waiting cards and the queue's sums are known now
_sums: dict[tuple, object] = {}  # the database's sums over the queue (snapshot), by what the queue was when they were read
_info: dict[str, dict] = {}  # job id -> its summary: read from its queue row (or its graph) once per server run

KEPT = 2000  # summaries kept in memory (the rest are read from job_info when asked for): a page's and the running jobs', many times over. 20,000 held 63 MB
_waiting = 0  # the jobs waiting at the last look
_read_after: tuple = (None, None)  # (the database, the place in line the background reading has reached)
_read_upto: tuple = ()  # (the database, the queue's last row) when every job in line had been read: none newer, nothing to read
DESCRIBE_AT_ONCE = 300
NEWEST = 2000  # how far back from the last job queued a round looks for unread ones first
AT_A_LOOK = 40  # jobs read by a request that looks at the queue (a few tens of milliseconds); the rest by background/describe.py
FEW_FOUND = 5000  # jobs a search finds, up to which they are read and sorted themselves (past it, the sorted list is walked for them)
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
        rows += c.execute(f"""SELECT q.rowid AS card, q.id, q.graph, q.extra, q.created_at, q.profile, q.source, q.task,
                              (SELECT s.kind FROM submissions s WHERE s.prompt_id = q.id) AS sent_kind,
                              (SELECT s.what FROM submissions s WHERE s.prompt_id = q.id) AS sent_what, {placeholders.SIG},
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
        task = jobdims.task_of(r["task"], r["sent_kind"], r["sent_what"], r["source"])  # what it does: Extend, Redraw, Enhance · Face...
        info = _keep(pid, {**info, "task": task or None})
        out.append((pid, json.dumps(info), info["sig"], k["model"], k["w"], k["h"], k["steps"], json.dumps(image) if image else None,
                    *jobdims.dims(info, r["source"], task)))
    c.executemany(f"""INSERT OR REPLACE INTO job_info (id, summary, job_sig, k_model, k_w, k_h, k_steps, as_image, {', '.join(jobdims.COLS)})
                      VALUES ({', '.join('?' * (8 + len(jobdims.COLS)))})""", out)
    # what each one's time depends on, by its number, on its row in the queue: the line is counted from one index (_ahead)
    at = jobdims.COLS.index("d_key") + 8
    c.executemany("INSERT OR IGNORE INTO job_keys (k) VALUES (?)", [(k,) for k in {o[at] for o in out}])
    c.executemany("UPDATE queue SET kid = (SELECT kid FROM job_keys WHERE k = ?) WHERE id = ? AND kid IS NULL", [(o[at], o[0]) for o in out])
    c.commit()
    if rows:
        _read()  # the page's sums that need them (duplicates, time left) read again, whoever read the jobs (background/describe.py, a page of the Queue)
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
    "task": lambda j: j.get("task") or "?",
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
    "task": lambda j: (j.get("task") or "").lower(),
}


def _text(j: dict) -> str:
    """Everything a job's row and details say, as one text to search: in any case (also of letters with accents)."""
    h = j.get("prompt_hash")  # found with or without the # the gallery copies it with
    loras = [x for l in j.get("loras") or [] for x in (l.get("name"), l.get("alias"))]
    said = (j.get("prompt_alias"), j.get("positive"), j.get("negative"), j.get("model"), j.get("model_alias"), *loras, j.get("family_label"),
            j.get("sampler"), j.get("scheduler"), j.get("size"), j["source"], j.get("seed"), h and f"#{h}", j.get("task"))
    return " ".join(str(x) for x in said if x is not None).casefold()


SHORTEST = 3  # the letters a word has, at least, to be looked for in a prompt's text: the text index (db.JOB_TEXT) goes by runs of three


def _short_number(w: str) -> bool:
    return len(w) < SHORTEST and w.isascii() and w.isdigit()


def _in_text(w: str) -> list[str]:
    """The parts of a word ("out/dre": the parts of a name) the text index can find: those of three letters or more."""
    return [x for x in w.split("/") if len(x) >= SHORTEST]


def _numbers(j: dict) -> set:
    """A job's numbers: its seed, steps, CFG, width and height."""
    return {x for x in (j.get("seed"), j.get("steps"), j.get("cfg"), *_area_sides(j)) if isinstance(x, (int, float)) and not isinstance(x, bool)}


def _area_sides(j: dict) -> tuple:
    w, _, h = str(j.get("size") or "").partition("×")
    return (int(w), int(h)) if w.isdigit() and h.isdigit() else ()


def _fields(j: dict) -> str:
    """All a job says but its prompts, folded: the names it goes by (its prompt's collection, its model, its LoRAs),
    its family, sampler, scheduler, size and where it was queued from. Few distinct values each, whatever the queue's
    length: a word of any length is looked for in them."""
    said = (j.get("prompt_alias"), j.get("model"), *(l.get("name") for l in j.get("loras") or []), j.get("family_label"), j.get("sampler"),
            j.get("scheduler"), j.get("size"), j.get("source"), j.get("task"))
    return " ".join(str(x) for x in said if x).casefold()


def _has(w: str, j: dict) -> bool:
    """Whether a job has one word of a search (folded). What the word is looked for in goes by its length:
    - three letters or more (in one of its parts, for the parts of a name): all the job says, its prompts included;
    - shorter, a number: the job's numbers alone (_numbers), as the whole number;
    - shorter, otherwise: all but the prompts (_fields), and the start of the prompt's hash for "#a".
    A prompt's text is the one thing with no end of distinct values, and its index holds runs of three letters."""
    if _short_number(w):
        return int(w) in _numbers(j)
    if _in_text(w):
        return matching.matcher(w)(_text(j))
    return matching.matcher(w)(_fields(j)) or (len(w) > 1 and w[0] == "#" and str(j.get("prompt_hash") or "").startswith(w[1:]))


def short_words(q: str) -> list[str]:
    """The words of a search that were not looked for in the prompts' text: too short for it (the Queue says so)."""
    return [w for w in q.casefold().split() if not _in_text(w) and not _short_number(w)]


def found(q: str, j: dict) -> bool:
    """Every word typed is in the job (_has), in any order, like the Tools search ("out/dre" for the parts of a name:
    matching.py). The Queue's list is searched by the database (snapshot), to the same answer."""
    return all(_has(w, j) for w in q.casefold().split())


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
    summary (describe). A search, a sort or a grouping is the database's too: by job_info's columns and their indexes
    (jobdims.py), the page's jobs alone read.
    ids_of: the ids of the jobs listed (every page), instead: "" all of them, else one group's.
    light: what the tab shows first, alone: the running jobs and the page. The sums over the whole queue (time left,
    duplicates) and the finished jobs are left out (0, None, []): asked for beside it (totals, finished_jobs)."""
    from . import users
    # a user sees their own space's jobs and nothing else: not that others wait or run, nor where theirs stand among them
    w0 = users.current()
    only = None if (w0 is None or w0.root) else users.profile_id()
    mine_sql = "" if only is None else f" AND q.profile = {int(only)}"
    waiting_sql = f"q.state = '{JOB.WAITING}'{mine_sql}"
    words = q.casefold().split()
    every = bool(words) or sort in SORTS or group in GROUPS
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
            base["anyway"] = care.CLEAR in care.of(r["care"]) or None
        return base | _public(s, nm) if described else base

    runs, free_at = [], []  # free_at: when each engine at work is free again (None: not known)
    for run_row in ([] if ids_of is not None else run_rows):
        run = job(run_row, "running")
        t = (monitor.snapshot(run_row["id"]) if monitor else {}).get("task")  # its engine's
        t = live.doing(c, run_row["id"], t) if t and mine(run_row) else t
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
        run["stage"] = t["stage"] if t and mine(run_row) else None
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
            "paused": jobqueue.paused(c) if only is None else False,  # pausing is root's, and root's to know
            "held": jobqueue.why_held(c), "short": short_words(q)}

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

    # a search, a sort or a grouping: the database orders and pages the list from job_info's columns and indexes
    # (jobdims.py), and only the page's jobs are read
    unread = c.execute(f"SELECT COUNT(*) FROM queue q INDEXED BY ix_queue_ahead WHERE {waiting_sql} AND q.kid IS NULL").fetchone()[0]
    if unread:  # jobs not read yet: these now, as the background would (past that many, listed once it has read them)
        describe(c, EVERY_AT_ONCE, [r[0] for r in c.execute(f"""SELECT q.id FROM queue q INDEXED BY ix_queue_ahead WHERE {waiting_sql} AND q.kid IS NULL
                                                                 ORDER BY q.position, q.created_at LIMIT ?""", (EVERY_AT_ONCE,))])
        unread = max(0, unread - EVERY_AT_ONCE)
    read = _waiting - unread
    # a job's own columns are found by their index, and its row in the queue says whether it still waits, and where
    waits = "CROSS JOIN queue q INDEXED BY ix_queue_place ON q.id = j.id"
    for t in ("q_rank", "q_group"):  # each value of a column with its rank in the sort, or its group (_ranked)
        c.execute(f"CREATE TEMP TABLE IF NOT EXISTS {t} (v TEXT PRIMARY KEY, r, label TEXT) WITHOUT ROWID")
        c.execute(f"CREATE INDEX IF NOT EXISTS temp.ix_{t} ON {t}(r, v)")
    where, args = waiting_sql, []
    al, pal = nm
    found = 0
    if words:
        # the jobs found, by their numbers in job_words. Each word's jobs are a few quick lookups put together, one for
        # each thing the word is looked for in (_has): the text index for a job's own words, and the index of each
        # column whose values have the word (names included), these few values matched here
        c.execute("CREATE TEMP TABLE IF NOT EXISTS q_found (r INTEGER PRIMARY KEY)")
        c.execute("DELETE FROM q_found")
        numbered = "SELECT w.n FROM job_info j JOIN job_words w ON w.id = j.id WHERE"

        def having(col: str, test) -> list[str]:
            """The values of a column that pass a test of the job they stand for."""
            return [v for v in _distinct(c, col) if test(_as_job(col, v, nm))]
        for n, w in enumerate(words):
            sets, wargs = [], []
            hit = matching.matcher(w)
            long = _in_text(w)
            if _short_number(w):
                named = {"d_seed": [jobdims.SEED.format(int(w))], "d_settings": having("d_settings", lambda j, w=w: int(w) in _numbers(j)),
                         "d_size": having("d_size", lambda j, w=w: int(w) in _numbers(j))}
            elif long:  # its own words (the text index), and the names given
                named = {"d_hash": [h for h, name in pal.items() if h and hit(name.casefold())],
                         "d_model": [f for (kind, f), name in al.items() if kind == "model" and name and hit(name.casefold())],
                         "d_loras": [v for v in _distinct(c, "d_loras") if hit(_names_of("d_loras", v, nm))]}
                sets, wargs = ["SELECT rowid FROM job_text WHERE job_text MATCH ?"], [" ".join('"' + x.replace('"', '""') + '"' for x in long)]
                if long != [w]:  # the parts of a name: the jobs with each part, their words then read for the whole of it
                    sets[0] += " AND text LIKE ? ESCAPE '\\'"
                    wargs.append("%" + "%/%".join(x.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") for x in w.split("/")) + "%")
            else:  # a short word: all but the prompts' text
                named = {"d_hash": [h for h, name in pal.items() if h and hit(name.casefold())]} | \
                    {col: having(col, lambda j, hit=hit: hit(_fields(j))) for col in ("d_model", "d_loras", "d_family", "d_settings", "d_size", "d_source", "d_task")}
                if len(w) > 1 and w[0] == "#":  # the start of a prompt's hash: a stretch of its index
                    sets, wargs = [f"{numbered} j.d_hash >= ? AND j.d_hash < ?"], [w[1:], w[1:] + "\uffff"]
            for col, values in named.items():
                for k in range(0, len(values), 500):
                    part = values[k:k + 500]
                    sets.append(f"{numbered} j.{col} IN ({','.join('?' * len(part))})")
                    wargs += part
            if not sets:  # the word is in nothing: no job has every word
                c.execute("DELETE FROM q_found")
                break
            if n == 0:
                c.execute(f"INSERT OR IGNORE INTO q_found (r) {' UNION '.join(sets)}", wargs)
            else:
                c.execute(f"DELETE FROM q_found WHERE r NOT IN ({' UNION '.join(sets)})", wargs)
        found = c.execute("SELECT COUNT(*) FROM q_found").fetchone()[0]
        where += " AND (SELECT w.n FROM job_words w WHERE w.id = j.id) IN (SELECT r FROM q_found)"
    few = bool(words) and found <= FEW_FOUND  # few jobs found: these are read and put in order, rather than the whole list walked for them
    # the list's order: the sort's (its column's own order, or the rank of each of the column's values), then the queue's
    scol = SORT_COL.get(sort)
    front, by = "", []
    own = OWN_ORDER.get(sort)  # a column whose own order is the sort's: read in the order of its index
    if own:
        scol = None
        by = [f"j.{own}{' DESC' if desc else ''}"]
        front = f"job_info j INDEXED BY ix_job_info_{own} {waits}"
    elif scol:
        _ranked(c, "q_rank", scol, SORTS[sort], None, nm, est, sort)
        by = [f"s.r{' DESC' if desc else ''}"]
        front = f"q_rank s CROSS JOIN job_info j INDEXED BY ix_job_info_{scol} ON j.{scol} = s.v {waits}"
    groups = []
    gcol = GROUP_COL.get(group)
    if gcol:
        labels = _ranked(c, "q_group", gcol, None, GROUPS[group], nm, est, group)
        # each group's jobs counted by the database, by the values of its columns (few), and put in the order their
        # first job comes in the list: by the sort, then by the queue's order
        ranked = bool(scol)
        first_of = f"{'MAX' if desc else 'MIN'}(j.{own})" if own else "s.r" if ranked else "0"
        tally: dict[str, list] = {}  # label -> [jobs, seconds, some can't be told, its first job's sort value, that job's place]
        counted = f"q_found f CROSS JOIN job_words fw ON fw.n = f.r CROSS JOIN job_info j ON j.id = fw.id {waits}" if words else \
            f"job_info j INDEXED BY ix_job_info_{gcol} {waits}"  # a search: the jobs found alone
        for v, key, first_at, n, pos in c.execute(f"""SELECT j.{gcol}, j.d_key, {first_of}, COUNT(*), MIN(q.position) FROM {counted}
                                                      {f'LEFT JOIN q_rank s ON s.v = j.{scol}' if ranked else ''}
                                                      WHERE {waiting_sql if words else where} GROUP BY 1, 2{', 3' if ranked else ''}""", args):
            secs = est.seconds(dict(zip(("model", "w", "h", "steps"), json.loads(key)))) if key else None
            first_at = (-1 if ranked else "") if first_at is None else first_at
            g = tally.setdefault(labels[v] if v in labels else GROUPS[group]({"source": "ComfyShelf"}), [0, 0.0, False, first_at, pos])
            g[0] += n
            g[1] += secs * n if secs is not None else 0
            g[2] = g[2] or secs is None
            if (first_at > g[3] if desc else first_at < g[3]) or (first_at == g[3] and pos < g[4]):
                g[3], g[4] = first_at, pos
        at = sorted(sorted(tally, key=lambda k: tally[k][4]), key=lambda k: tally[k][3], reverse=desc)  # (stable: the queue's order among equals)
        groups = [{"key": k, "count": tally[k][0], "seconds": None if tally[k][2] else tally[k][1]} for k in at]
        rank = {k: n for n, k in enumerate(at)}
        c.executemany("UPDATE q_group SET r = ? WHERE v = ?", [(rank.get(label), v) for v, label in labels.items()])
        # the groups in turn, each one's jobs found by the grouping's index; the sort's rank is looked up for each
        front = f"q_group g CROSS JOIN job_info j INDEXED BY ix_job_info_{gcol} ON j.{gcol} = g.v {waits}" + \
            (f" LEFT JOIN q_rank s ON s.v = j.{scol}" if scol else "")
        by = ["g.r", *by]
    if few:
        front = f"q_found f CROSS JOIN job_words fw ON fw.n = f.r CROSS JOIN job_info j ON j.id = fw.id {waits}" + (f" CROSS JOIN q_group g ON g.v = j.{gcol}" if gcol else "") + \
            (f" LEFT JOIN q_rank s ON s.v = j.{scol}" if scol else "")
    one = " AND g.label = ?" if gcol and ids_of else ""  # one group's jobs alone
    # (a search alone: the line in its own order, each job's words read as it comes)
    listed = f"FROM {front or 'queue q INDEXED BY ix_queue_ahead CROSS JOIN job_info j ON j.id = q.id'} WHERE {where}{one} ORDER BY {', '.join([*by, 'q.position', 'q.created_at'])}"
    if ids_of is not None:
        got = [r[0] for r in c.execute(f"SELECT j.id {listed}", (*args, ids_of) if one else args)]
        c.commit()
        return got
    if not words:
        shown = read
    elif only is None:  # every job found but those no longer in line: these are few, the jobs found may be most of the queue
        shown = found - c.execute(f"""SELECT COUNT(*) FROM queue q INDEXED BY ix_queue_ahead CROSS JOIN job_words w ON w.id = q.id
                                      WHERE q.state IN {sql_in((JOB.RUNNING, *ENDED))} AND w.n IN (SELECT r FROM q_found)""").fetchone()[0]
    else:
        shown = c.execute(f"""SELECT COUNT(*) FROM q_found f CROSS JOIN job_words w ON w.n = f.r CROSS JOIN queue q INDEXED BY ix_queue_place ON q.id = w.id
                              WHERE {waiting_sql}""").fetchone()[0]
    offset = max(0, min(offset, max(0, shown - 1)))
    page = c.execute(f"SELECT j.id, q.position, q.created_at{', g.label' if gcol else ''} {listed} LIMIT ? OFFSET ?", (*args, limit, offset)).fetchall()
    page_ids = [r[0] for r in page]
    marks = ",".join("?" * len(page_ids))
    rows = {r["id"]: dict(r) for r in c.execute(f"SELECT {jobqueue.LIGHT} FROM queue WHERE id IN ({marks})", page_ids)} if page_ids else {}
    ahead = _ahead(c, [(r[0], r[1], r[2]) for r in page], only, est)
    sigs = {pid: _what(c, pid)["sig"] for pid in page_ids}
    made = _made(c, list(set(sigs.values())))
    first: dict[str, str] = {}
    for sig in {x for x in sigs.values() if x}:
        f = c.execute(f"""SELECT q.id FROM job_info j JOIN queue q ON q.id = j.id WHERE j.job_sig = ? AND q.state IN {sql_in(ACTIVE)}{mine_sql}
                          ORDER BY q.state = '{JOB.RUNNING}' DESC, q.position, q.created_at LIMIT 1""", (sig,)).fetchone()
        if f:
            first[sig] = f[0]
    known = None not in free
    jobs = []
    for r in page:
        pid = r[0]
        if pid not in rows:
            continue
        j = job(rows[pid], "pending")
        pos, secs, unknown = ahead[pid]
        j["pos"] = pos
        if root and n_engines > 1 and rows[pid]["pin"]:
            j["pin"], j["card"] = rows[pid]["pin"], cards.get(rows[pid]["pin"])
        if only is not None:
            j["number"] = pos
        sig = sigs[pid]
        j["dup_of"] = first.get(sig) if sig and first.get(sig) != pid else None
        j["made"] = made.get(sig)
        j["starts"] = min(_fill(free, secs)) if only is None and known and not unknown else None  # type: ignore[arg-type]
        if gcol:
            j["group"] = r[3]
        jobs.append(j)
    c.commit()  # (the temporary tables: nothing of the database's own was written)
    if light:
        repeats, dups, done, all_unknown = 0, 0, None, 0
    else:
        if (mark, "dups", P) not in _sums and only is None:
            whole()
        if (mark, "dups", P) not in _sums:
            _sums[(mark, "dups", P)] = _dups(c, only, P)
        repeats, dups = _sums[(mark, "dups", P)]
        all_secs, all_unknown = work()
        done = _fill(free, all_secs) if known and not all_unknown else None  # type: ignore[arg-type]
    return base | {"pending": jobs, "total": _waiting, "shown": shown, "offset": offset, "limit": limit, "groups": groups,
                   "dups": dups, "repeats": repeats, "done_at": max(done) if done and (runs or _waiting) and only is None else None,
                   "unknown": all_unknown + sum(r["left"] is None for r in runs)}


def _ahead(c, page: list[tuple], only: int | None, est) -> dict[str, tuple]:
    """For each of a page's jobs (id, its place's two values in line): its number in line, the seconds of work ahead
    of it and how many of the jobs ahead can't be told. Counted from the line's index (ix_queue_ahead), each stretch
    of the line between two of the page's jobs once: no job's row is read."""
    mine = "" if only is None else f" AND profile = {int(only)}"
    takes = {kid: est.seconds(dict(zip(("model", "w", "h", "steps"), json.loads(k)))) for kid, k in c.execute("SELECT kid, k FROM job_keys").fetchall()}
    out, n, secs, unknown = {}, 0, 0.0, 0
    last: tuple | None = None
    for pid, pos, at in sorted(page, key=lambda r: (r[1], r[2] or 0)):
        after, args = ("", ()) if last is None else (" AND (position, created_at) >= (?, ?)", last)
        for kid, k in c.execute(f"""SELECT kid, COUNT(*) FROM queue INDEXED BY ix_queue_ahead
                                    WHERE state = '{JOB.WAITING}'{after} AND (position, created_at) < (?, ?){mine} GROUP BY kid""", (*args, pos, at)).fetchall():
            e = takes.get(kid)
            n += k
            unknown += k if e is None else 0
            secs += e * k if e is not None else 0
        out[pid] = (n + 1, secs, unknown)
        last = (pos, at)
    return out


# which of job_info's columns (jobdims.py) each sort and each grouping goes by
OWN_ORDER = {"seed": "d_seed", "hash": "d_hash"}
SORT_COL = {"prompt": "d_prompt", "model": "d_model", "loras": "d_loras", "size": "d_size", "steps": "d_settings", "cfg": "d_settings",
            "sampler": "d_settings", "scheduler": "d_settings", "settings": "d_settings", "takes": "d_key", "task": "d_task"}
GROUP_COL = {"prompt": "d_prompt", "model": "d_model", "family": "d_family", "loras": "d_loras", "source": "d_source", "task": "d_task"}


def _distinct(c, col: str) -> list[str]:
    """The distinct values of one of job_info's columns: few (models, prompts, sizes), read from its index."""
    return [r[0] for r in c.execute(f"SELECT DISTINCT {col} FROM job_info WHERE {col} IS NOT NULL")]


def _as_job(col: str, v: str, names: tuple[dict, dict], est=None) -> dict:
    """A column's value as the part of a job it stands for, with the names the user gave (aliases): what SORTS and
    GROUPS read."""
    al, pal = names
    if col == "d_prompt":
        h, positive = json.loads(v)
        return {"prompt_hash": h or None, "positive": positive or None, "prompt_alias": pal.get(h or "")}
    if col == "d_model":
        return {"model": (al.get(("model", v)) or v) if v else None}
    if col == "d_loras":
        return {"loras": [{"name": al.get(("lora", x)) or x} for x in json.loads(v)]}
    if col == "d_settings":
        return dict(zip(("steps", "cfg", "sampler", "scheduler"), json.loads(v)))
    if col == "d_key":
        return {"estimate": est.seconds(dict(zip(("model", "w", "h", "steps"), json.loads(v)))) if est else None}
    return {{"d_size": "size", "d_family": "family_label", "d_source": "source", "d_task": "task"}[col]: v or None}


def _names_of(col: str, v: str, names: tuple[dict, dict]) -> str:
    """The names given to a column's value (a prompt's collection, a model's or a LoRA's alias), folded: what a search
    finds beside the job's own words."""
    j = _as_job(col, v, names)
    said = (j.get("prompt_alias"), j.get("model") if col == "d_model" and j.get("model") != v else None, *(l["name"] for l in j.get("loras") or []))
    return " ".join(str(x) for x in said if x).casefold()


def _ranked(c, table: str, col: str, key, label, names: tuple[dict, dict], est, what: str = "") -> dict[str, str]:
    """The temporary table `table` filled with each distinct value of a column and its rank by `key` (a sort's: equal
    keys share a rank, so the queue's order decides among them), or its `label` (a grouping's). {value: label}.
    Kept as it is while nothing it was made from has changed (no job read since, the same names, the same times)."""
    al, pal = names
    stamp = json.dumps([col, what, c.execute("SELECT MAX(rowid) FROM job_info").fetchone()[0], hash(frozenset(al.items())), hash(frozenset(pal.items())),
                        list(_est[:2]) if col == "d_key" else None], default=str)
    c.execute("CREATE TEMP TABLE IF NOT EXISTS q_stamp (t TEXT PRIMARY KEY, stamp TEXT)")
    if tuple(c.execute("SELECT stamp FROM q_stamp WHERE t = ?", (table,)).fetchone() or ()) == (stamp,):
        return dict(c.execute(f"SELECT v, label FROM {table}").fetchall()) if label else {}
    c.execute(f"DELETE FROM {table}")
    jobs = {v: {"source": "ComfyShelf", "estimate": None} | _as_job(col, v, names, est) for v in _distinct(c, col)}
    ranks: dict[str, int] = {}
    if key:
        keys = {v: key(j) for v, j in jobs.items()}
        n, last = -1, object()
        for v in sorted(keys, key=keys.get):
            if keys[v] != last:
                n, last = n + 1, keys[v]
            ranks[v] = n
    labels = {v: label(j) for v, j in jobs.items()} if label else {}
    c.executemany(f"INSERT INTO {table} (v, r, label) VALUES (?, ?, ?)", [(v, ranks.get(v), labels.get(v)) for v in jobs])
    c.execute("INSERT OR REPLACE INTO q_stamp (t, stamp) VALUES (?, ?)", (table, stamp))
    return labels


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
