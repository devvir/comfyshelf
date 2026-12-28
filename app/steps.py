"""Where in a job the machine's memory is taken. An engine says, for each node of the job it ran, what its process held
as the node began and the most it held meanwhile (engine/comfyshelf_live/steps.py). Kept for the job's models and
size, like what the whole job took (measures.py), the steps of the last such job say what one running now will still
take from the node it is at: a job past its decode is no longer kept room for, and one still to reach it is, however
long ago it started.

A step is known by its node's id and kind, so what was kept counts only for a job made from the same workflow. Only
those two and the figures are kept: nothing of what the job was asked to make."""
from __future__ import annotations

import json
import sqlite3
import time

from . import measures


def _kind(graph: dict, node: str) -> str | None:
    n = graph.get(str(node))
    return n.get("class_type") if isinstance(n, dict) else None


def told(steps, graph: dict) -> list[dict]:
    """An engine's steps for a job, as they are kept: each with its node's kind, in the order they ran. A step of a
    node the workflow does not have (one a node made while it ran) is left out."""
    out = []
    for s in steps or []:
        if isinstance(s, dict) and isinstance(s.get("most"), int) and (kind := _kind(graph, s.get("node"))):
            out.append({"node": str(s["node"]), "kind": kind, "at": s.get("at") or 0, "ram": int(s.get("ram") or 0), "most": s["most"]})
    return out


def merged(old: list[dict], new: list[dict]) -> list[dict]:
    """What was kept, put right by a job that just ran. A node the engine did not run this time (it had its result
    from the job before) keeps what was known of it, in its place."""
    fresh = {(s["node"], s["kind"]): s for s in new}
    out, placed = [], set()
    for s in old:
        k = (s["node"], s["kind"])
        out.append(fresh.get(k, s))
        placed.add(k)
    for i, s in enumerate(new):  # one not known before goes after the step that ran before it
        k = (s["node"], s["kind"])
        if k not in placed:
            before = (new[i - 1]["node"], new[i - 1]["kind"]) if i else None
            where = next((j + 1 for j, o in enumerate(out) if (o["node"], o["kind"]) == before), 0)
            out.insert(where, s)
            placed.add(k)
    return out


def known(c: sqlite3.Connection, models: frozenset[str], cls: int | None) -> list[dict] | None:
    """The steps kept for such a job (measures.nearest: its own size, else the nearest). None: never seen."""
    got = measures.nearest({k: v for k, v in measures.rows(c, models, "steps", "steps_seen").items() if k is None or cls is not None}, cls) if models else None
    try:
        return json.loads(got) if got else None
    except ValueError:
        return None


def keep(c: sqlite3.Connection, models: frozenset[str], cls: int | None, steps, graph: dict) -> None:
    """A job ran, or ran until its engine was stopped under it: its steps are kept for the next such job."""
    new = told(steps, graph)
    if not models or not new:
        return
    key = measures.at(models, cls)
    r = c.execute("SELECT steps FROM steps_seen WHERE models = ?", (key,)).fetchone()
    try:
        old = json.loads(r[0]) if r else []
    except ValueError:
        old = []
    c.execute("INSERT INTO steps_seen (models, steps, at) VALUES (?,?,?) ON CONFLICT(models) DO UPDATE SET steps = excluded.steps, at = excluded.at",
              (key, json.dumps(merged(old, new)), time.time()))


def still(steps: list[dict] | None, graph: dict, node, ran=()) -> int | None:
    """The most a job's engine will hold from the node the job is at to its end, as the last such job did. ran: the
    nodes its engine ran so far, in order. None: not known (nothing kept, or the job is not at a step that was seen)."""
    if not steps or node is None:
        return None
    at = {(s["node"], s["kind"]): i for i, s in enumerate(steps)}
    here = at.get((str(node), _kind(graph, node)))
    if here is None:  # a node not seen before: from the step after the last one that was
        last = next((at[k] for n in reversed([str(x) for x in ran]) if (k := (n, _kind(graph, n))) in at), None)
        if last is None:
            return None
        here = last + 1
    return max((s["most"] for s in steps[here:]), default=0)


_kinds: dict[str, dict] = {}  # each job's nodes and their kinds, read once: a job's workflow does not change


def workflow(c: sqlite3.Connection, pid: str) -> dict:
    """A queued job's nodes, each with its kind and nothing else of it."""
    if pid not in _kinds:
        r = c.execute("SELECT graph FROM queue WHERE id = ?", (pid,)).fetchone()
        try:
            graph = json.loads(r[0] or "{}") if r else {}
        except ValueError:
            graph = {}
        _kinds[pid] = {k: {"class_type": n.get("class_type")} for k, n in graph.items() if isinstance(n, dict)}
        for k in list(_kinds)[:-200]:
            _kinds.pop(k)
    return _kinds[pid]


def to_come(c: sqlite3.Connection, pid: str, models: frozenset[str], cls: int | None, node, ran) -> int | None:
    """The most the engine running this job will hold from here to the job's end. ran: the engine's steps so far."""
    return still(known(c, models, cls), workflow(c, pid), node, [s.get("node") for s in ran or [] if isinstance(s, dict)])


def kept_for(c: sqlite3.Connection, pid: str, models: frozenset[str], cls: int | None, ran) -> None:
    """This job's steps, as its engine said them, kept for the next such job."""
    keep(c, models, cls, ran, workflow(c, pid))
