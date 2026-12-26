"""A job opened on the canvas as the template it was made from, with the job's values in it.

A job is flat: every node of every part, side by side. Laid out as it is (canvas.to_workflow), a long video is
hundreds of nodes and thousands of links, though it was made from a template of a few boxes (subgraphs), one for
each part. Here the template is found again from the job (the same nodes, by id and kind), the job's values are put
into it, and the result is checked: it is given only when the job it makes is the job, value for value. Otherwise
the job is laid out flat, as before.

Where a value goes: on the box that shows it (a subgraph's own input, or a widget it shows of a node inside), else
on the node inside, in a copy of the subgraph that is that box's alone, since the boxes of a template share one."""
from __future__ import annotations

import copy
import json
import random
import uuid
from typing import Any

from . import canvas, templates
from .graph import is_link
from .canvas import SUB_IN, _links, laid, promoted_index, subgraphs

Defs = canvas.Defs
ROUNDS = 4  # a choice that brings other fields (a dynamic combo) is set first, its fields in the next round


def signature(job: dict) -> tuple:
    """What tells a job's template: its nodes, by id and kind."""
    return tuple(sorted((str(k), str(n.get("class_type"))) for k, n in job.items()))


def _plain(v: Any) -> Any:
    """A job's value as a workflow file keeps it (a list or a curve is wrapped in a job)."""
    return v["__value__"] if isinstance(v, dict) and "__value__" in v else v


_is_link = is_link


def _node(graph: dict, nid: str) -> dict | None:
    return next((n for n in graph.get("nodes") or [] if str(n.get("id")) == nid), None)


def _at(inst: dict, i: int, value: Any) -> None:
    vals = list(inst.get("widgets_values") or []) if isinstance(inst.get("widgets_values"), list) else []
    vals += [None] * (i + 1 - len(vals))
    vals[i] = value
    inst["widgets_values"] = vals


def _put(node: dict, d: dict | None, name: str, value: Any) -> bool:
    """A node's own widget set (its widgets_values, in the page's order)."""
    if d is None:
        return False
    vals = node.get("widgets_values")
    ws = laid(node, d)
    if isinstance(vals, dict):
        vals[name] = value
        return True
    vals = list(vals or [])
    while len(vals) > len(ws) and vals[-1] is None:
        vals.pop()
    if len(vals) < len(ws):
        vals += [w["default"] if "default" in w else canvas._default(w["spec"]) if w.get("spec") else None for w in ws[len(vals):]]
    at = next((i for i, w in enumerate(ws) if w["prompt"] and w["input"] == name), None)
    if at is None or len(vals) != len(ws):  # (fields nobody can tell apart: a value would go to the wrong one)
        return False
    vals[at] = value
    node["widgets_values"] = vals
    return True


def _set_input(chain: list, depth: int, k: int, value: Any) -> bool:
    """A subgraph's input k set on the box chain[depth]: its own value for it, or, when the box holding it feeds
    it from its own input, that box's."""
    inst, sub, holder = chain[depth]
    slots = sub.get("inputs") or []
    if k >= len(slots):
        return False
    name = slots[k].get("name")
    host = next((h for h in inst.get("inputs") or [] if h.get("name") == name), None)
    if host and host.get("link") is not None:
        l = _links(holder).get(host["link"])
        return bool(l and l["origin_id"] == SUB_IN and depth > 0 and _set_input(chain, depth - 1, l["origin_slot"], value))
    proxies = (inst.get("properties") or {}).get("proxyWidgets")
    if isinstance(proxies, list) and proxies:
        at = next((i for i, p in enumerate(proxies) if isinstance(p, list) and len(p) > 1 and str(p[0]) == "-1" and p[1] == name), -1)
    else:
        at = promoted_index(sub, k)
    if at < 0:
        return False
    _at(inst, at, value)
    return True


def _uses(wf: dict, sid: str) -> int:
    return sum(1 for g in (wf, *subgraphs(wf).values()) for n in g.get("nodes") or [] if n.get("type") == sid)


def _own(wf: dict, inst: dict) -> dict:
    """The box's subgraph, its alone: a copy when other boxes share it."""
    subs = subgraphs(wf)
    sub = subs[inst["type"]]
    if _uses(wf, sub["id"]) < 2:
        return sub
    mine = copy.deepcopy(sub)
    mine["id"] = str(uuid.uuid4())
    wf.setdefault("definitions", {}).setdefault("subgraphs", []).append(mine)
    inst["type"] = mine["id"]
    return mine


def _set(wf: dict, defs: Defs, path: list[str], name: str, value: Any) -> bool:
    subs = subgraphs(wf)
    chain, graph = [], wf
    for seg in path[:-1]:
        inst = _node(graph, seg)
        if inst is None or inst.get("type") not in subs:
            return False
        chain.append((inst, subs[inst["type"]], graph))
        graph = subs[inst["type"]]
    node = _node(graph, path[-1])
    if node is None:
        return False
    if chain:
        inst, sub, _ = chain[-1]
        proxies = (inst.get("properties") or {}).get("proxyWidgets")
        for i, p in enumerate(proxies if isinstance(proxies, list) else []):  # a widget of this node shown on its box
            if isinstance(p, list) and len(p) > 1 and str(p[0]) == str(node["id"]) and p[1] == name:
                _at(inst, i, value)
                return True
        slot = next((x for x in node.get("inputs") or [] if x.get("name") == name), None)
        l = _links(sub).get(slot["link"]) if slot and slot.get("link") is not None else None
        if l is not None:  # fed by an input of the subgraph: the box's value for it
            return bool(l["origin_id"] == SUB_IN and _set_input(chain, len(chain) - 1, l["origin_slot"], value))
        graph = wf  # the node's own widget: in subgraphs that are these boxes' alone
        for seg in path[:-1]:
            graph = _own(wf, _node(graph, seg))
        node = _node(graph, path[-1])
    return _put(node, defs(node["type"]), name, value)


def _same(a: dict, b: dict) -> bool:
    return a.keys() == b.keys() and all(a[k].get("class_type") == b[k].get("class_type") and a[k].get("inputs") == b[k].get("inputs") for k in a)


def fill(template: dict, job: dict, defs: Defs) -> dict | None:
    """The template with the job's values in it, when the job it then makes is the job. None: it cannot say it."""
    wf = copy.deepcopy(template)
    try:
        for _ in range(ROUNDS):
            now = canvas.to_api(wf, defs, random.Random(0))
            if now.keys() != job.keys() or any(now[k].get("class_type") != job[k].get("class_type") for k in job):
                return None
            if _same(now, job):
                return wf
            changed = False
            for nid, n in job.items():
                have = now[nid].get("inputs") or {}
                for name, v in (n.get("inputs") or {}).items():
                    if not _is_link(v) and have.get(name) != v:
                        changed = _set(wf, defs, nid.split(":"), name, _plain(v)) or changed
            if not changed:
                return None
        return wf if _same(canvas.to_api(wf, defs, random.Random(0)), job) else None
    except (canvas.CanvasError, KeyError, IndexError, TypeError, AttributeError):
        return None


_KNOWN: dict[str, dict] = {}  # by template: its file's time, the kinds of node in it, and the jobs it makes, once asked


def _known(path: str) -> dict | None:
    """What is known of a template, read again when its file changed."""
    f = templates.file(path)
    try:
        at = f.stat().st_mtime_ns if f else None
        have = _KNOWN.get(path)
        if at is None or (have and have["at"] == at):
            return have if at is not None else None
        wf = json.loads(f.read_text())
        graphs = [wf, *subgraphs(wf).values()]
        kinds = frozenset(str(n.get("type")) for g in graphs for n in g.get("nodes") or [])
    except (OSError, ValueError, AttributeError, TypeError):
        return None
    _KNOWN[path] = {"at": at, "kinds": kinds, "jobs": None}
    return _KNOWN[path]


def _jobs(path: str, defs: Defs) -> dict[tuple, int | None]:
    """The signatures of the jobs a template makes: one, or one for every number of parts."""
    wf, out = json.loads(templates.file(path).read_text()), {}
    shelf = (wf.get("extra") or {}).get("shelf") or {}
    ch = shelf.get("choose_parts") if shelf.get("spec") else None
    for parts in (range(ch["min"], ch["max"] + 1) if isinstance(ch, dict) else (None,)):
        out.setdefault(signature(canvas.to_api(_built(wf, parts, defs), defs, random.Random(0))), parts)
    return out


def _find(job: dict, defs: Defs) -> tuple[str, int | None] | None:
    """The template that makes a job, and in how many parts. Only those with every kind of node the job has are worked
    out: the first job opened would otherwise wait for all of them. One the engine cannot run (a node not installed,
    or the engine is not up yet) is not remembered as such: the next job asks again."""
    kinds, sign = {str(n.get("class_type")) for n in job.values()}, signature(job)
    for t in (t for g in templates.index() for t in g["templates"]):
        known = _known(t["path"])
        if known is None or not kinds <= known["kinds"]:
            continue
        if known["jobs"] is None:
            try:
                known["jobs"] = _jobs(t["path"], defs)
            except (OSError, ValueError, KeyError, TypeError, AttributeError, canvas.CanvasError):
                continue
        if sign in known["jobs"]:
            return t["path"], known["jobs"][sign]
    return None


def _built(wf: dict, parts: int | None, defs: Defs) -> dict:
    shelf = (wf.get("extra") or {}).get("shelf") or {}
    if parts is None or parts == (shelf.get("choose_parts") or {}).get("default"):
        return wf
    from tools import templates as builder
    return builder.build(shelf["spec"], defs, parts=parts)[1]


def of_job(job: dict, defs: Defs) -> dict | None:
    """The template a job was made from, with the job's values: a workflow of a few boxes, not of every node. None:
    no template makes this job (made on the canvas, or changed since: a LoRA added, a node swapped)."""
    found = _find(job, defs)
    if found is None:
        return None
    f = templates.file(found[0])
    if f is None:
        return None
    return fill(_built(json.loads(f.read_text()), found[1], defs), job, defs)
