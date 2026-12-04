"""ComfyUI's workflow files (the canvas: nodes with positions, links, widget values in order) and the jobs they make
(the API format ComfyUI runs). What ComfyUI's own page does when you press Queue, done here, so any frontend
(ComfyShelf's canvas) or tool can turn a workflow file into a job, and a job back into a workflow to edit.

to_api() follows ComfyUI_frontend (src/utils/executionUtil.ts graphToPrompt, ExecutableNodeDTO): widget values
are read in the order the page makes widgets from each node's definition (with the page's own extra widgets:
"control after generate", a combo's filter list, an upload button), wildcards ({a|b}) are picked in prompts that
allow them, links are followed through Reroute, Primitive and Set/Get nodes, muted nodes are left out and bypassed
ones pass their inputs on. What it can't read faithfully (a node whose widgets a pack's own page code makes, a
group node, a subgraph not yet supported) is an error, never a guess.
"""
from __future__ import annotations

import random
import re
from typing import Any, Callable

Defs = Callable[[str], "dict | None"]

NEVER, BYPASS = 2, 4  # node modes: muted, bypassed
# nodes that live only on the page (PrimitiveString, PrimitiveInt... are real nodes ComfyUI runs)
VIRTUAL = {"Reroute", "PrimitiveNode", "Note", "MarkdownNote", "SetNode", "GetNode"}
WIDGET_TYPES = {"INT", "FLOAT", "STRING", "BOOLEAN", "COMBO"}
CONTROL = ("fixed", "increment", "decrement", "randomize")


class CanvasError(ValueError):
    pass


# ---------------------------------------------------------------- the widgets a node has, in the page's order
def _spec_options(spec: list) -> dict:
    return spec[1] if len(spec) > 1 and isinstance(spec[1], dict) else {}


def _spec_type(spec: list) -> str:
    t = spec[0] if spec else None
    return "COMBO" if isinstance(t, list) else str(t)


def input_specs(d: dict) -> list[tuple[str, list]]:
    """A definition's inputs in its order (required, then optional), without the hidden ones."""
    order = d.get("input_order") or {}
    out = []
    for part in ("required", "optional"):
        specs = (d.get("input") or {}).get(part) or {}
        for name in order.get(part) or list(specs):
            if name in specs:
                out.append((name, specs[name]))
    return out


def widgets(d: dict) -> list[dict]:
    """The widgets ComfyUI's page makes for a node, in order: {name, input (the input it sets, if any), prompt
    (sent in a job), spec}. widgets_values in a workflow file follow this order."""
    out = []
    for name, spec in input_specs(d):
        t, o = _spec_type(spec), _spec_options(spec)
        if t not in WIDGET_TYPES or o.get("forceInput"):
            continue
        out.append({"name": name, "input": name, "prompt": True, "spec": spec})
        control = o.get("control_after_generate")
        if t == "INT" and control is None:
            control = name in ("seed", "noise_seed")
        if control and t in ("INT", "FLOAT", "COMBO"):
            out.append({"name": "control_after_generate", "input": None, "prompt": False, "control_of": name,
                        "default": control if isinstance(control, str) else "randomize"})
            if t == "COMBO":
                out.append({"name": "control_filter_list", "input": None, "prompt": False})
        if t == "COMBO" and (o.get("image_upload") or o.get("video_upload") or o.get("animated_image_upload")):
            out.append({"name": "upload", "input": None, "prompt": False})
    return out


# ---------------------------------------------------------------- wildcards ({a|b}), as the page picks them
def dynamic_prompt(text: str, rng: random.Random = random) -> str:
    """{a|b} becomes a or b (nested, \\ escapes), after C-style comments are taken out: ComfyUI_frontend's
    processDynamicPrompt, for STRING inputs with dynamicPrompts."""
    s = re.sub(r"/\*[\s\S]*?\*/|//.*", "", text)
    i = 0

    def block() -> str:
        nonlocal i
        options, choice, depth = [], "", 0
        while i < len(s):
            c = s[i]
            i += 1
            if c == "\\":
                choice += "\\" + (s[i] if i < len(s) else "")
                i += 1
                continue
            if c == "{":
                depth += 1
            elif c == "}":
                if not depth:
                    break
                depth -= 1
            elif c == "|" and not depth:
                options.append(choice)
                choice = ""
                continue
            choice += c
        options.append(choice)
        return dynamic_prompt(rng.choice(options), rng)

    out = ""
    while i < len(s):
        c = s[i]
        i += 1
        if c == "\\":
            out += "\\" + (s[i] if i < len(s) else "")
            i += 1
        elif c == "{":
            out += block()
        else:
            out += c
    return re.sub(r"\\([{}|])", r"\1", out)


# ---------------------------------------------------------------- the workflow file
def _links(wf: dict) -> dict[int, dict]:
    """Links by id, from either form ([id, from, slot, to, slot, type], or objects)."""
    out = {}
    for l in wf.get("links") or []:
        if isinstance(l, list):
            out[l[0]] = {"id": l[0], "origin_id": l[1], "origin_slot": l[2], "target_id": l[3], "target_slot": l[4], "type": l[5]}
        else:
            out[l["id"]] = l
    return out


def _types(t: Any) -> set[str]:
    return {x.strip().upper() for x in str(t).split(",")} if t not in (None, "", 0) else {"*"}


def _valid(a: Any, b: Any) -> bool:
    """Litegraph's isValidConnection: same type, a wildcard, or lists sharing one."""
    ta, tb = _types(a), _types(b)
    return "*" in ta or "*" in tb or bool(ta & tb)


class _Graph:
    def __init__(self, wf: dict, defs: Defs):
        if (wf.get("extra") or {}).get("groupNodes"):
            raise CanvasError("group nodes (ComfyUI's old ones) aren't supported yet: convert them to subgraphs in ComfyUI")
        if (wf.get("definitions") or {}).get("subgraphs"):
            raise CanvasError("subgraphs aren't supported yet")
        self.nodes = {n["id"]: n for n in wf.get("nodes") or []}
        self.links = _links(wf)
        self.defs = defs
        self._defs: dict[str, dict | None] = {}

    def definition(self, n: dict) -> dict | None:
        t = n["type"]
        if t not in self._defs:
            self._defs[t] = None if t in VIRTUAL else self.defs(t)
        return self._defs[t]

    def input_link(self, n: dict, slot: int) -> dict | None:
        ins = n.get("inputs") or []
        lid = ins[slot].get("link") if slot < len(ins) else None
        return self.links.get(lid) if lid is not None else None

    def resolve_input(self, n: dict, slot: int, seen: set) -> tuple | None:
        """Where an input's value comes from: (node id, output slot) of a real node, or None."""
        link = self.input_link(n, slot)
        if link is None:
            return None
        src = self.nodes.get(link["origin_id"])
        if src is None:
            return None
        want = (n.get("inputs") or [])[slot].get("type")
        return self.resolve_output(src, link["origin_slot"], want, seen)

    def resolve_output(self, n: dict, slot: int, want: Any, seen: set) -> tuple | None:
        key = (n["id"], slot)
        if key in seen:
            raise CanvasError(f"links go round in a circle at node {n['id']}")
        seen = seen | {key}
        mode = n.get("mode", 0)
        if mode == NEVER:
            return None
        if mode == BYPASS:
            i = self._bypass_slot(n, slot, want)
            return None if i < 0 else self.resolve_input(n, i, seen)
        t = n["type"]
        if t == "GetNode":  # KJNodes: the value set by the SetNode of the same name
            name = (n.get("widgets_values") or [None])[0]
            setter = next((m for m in self.nodes.values() if m["type"] == "SetNode" and (m.get("widgets_values") or [None])[0] == name), None)
            if setter is None:
                raise CanvasError(f"Get node {n['id']}: no Set node named {name}")
            return self.resolve_input(setter, 0, seen)
        if t in VIRTUAL:  # a Reroute (or a Set node read directly): its input; a Primitive or a note: nothing
            return self.resolve_input(n, slot, seen) if n.get("inputs") else None
        return (n["id"], slot)

    @staticmethod
    def _bypass_slot(n: dict, slot: int, want: Any) -> int:
        ins, outs = n.get("inputs") or [], n.get("outputs") or []
        out_type = outs[slot].get("type") if slot < len(outs) else "*"
        if want in ("*", "", None):
            return slot if len(ins) > slot else (0 if ins else -1)
        if slot < len(ins) and _valid(ins[slot].get("type"), out_type) and _valid(ins[slot].get("type"), want):
            return slot
        exact = next((i for i, x in enumerate(ins) if x.get("type") == want), -1)
        if exact >= 0:
            return exact
        return next((i for i, x in enumerate(ins) if _valid(x.get("type"), out_type) and _valid(x.get("type"), want)), -1)


def widget_values(n: dict, d: dict) -> dict[str, Any]:
    """A node's widget values by input name (those sent in a job), from its widgets_values."""
    ws = widgets(d)
    vals = n.get("widgets_values")
    if isinstance(vals, dict):  # some packs save them by name
        return {w["input"]: vals[w["name"]] for w in ws if w["prompt"] and w["name"] in vals}
    vals = vals or []
    if len(vals) != len(ws):
        # a pack's page code made other widgets: reading them by position would send wrong values
        raise CanvasError(f"{n['type']} ({n['id']}): {len(vals)} widget values for {len(ws)} widgets: its node pack's page code makes others")
    return {w["input"]: v for w, v in zip(ws, vals) if w["prompt"]}


def _primitives(g: _Graph) -> None:
    """A Primitive node sets the widgets it's wired to (what the page does before queueing)."""
    for p in g.nodes.values():
        if p["type"] != "PrimitiveNode" or p.get("mode", 0) == NEVER:
            continue
        value = (p.get("widgets_values") or [None])[0]
        for out in p.get("outputs") or []:
            for lid in out.get("links") or []:
                link = g.links.get(lid)
                target = g.nodes.get(link["target_id"]) if link else None
                if not target:
                    continue
                slot = (target.get("inputs") or [])[link["target_slot"]]
                name = (slot.get("widget") or {}).get("name") or slot.get("name")
                target.setdefault("_set", {})[name] = value


def to_api(workflow: dict, defs: Defs, rng: random.Random = random) -> dict:
    """The job a workflow file makes, as ComfyUI's page would send it."""
    g = _Graph(workflow, defs)
    _primitives(g)
    out: dict[str, dict] = {}
    for n in sorted(g.nodes.values(), key=lambda n: n.get("order", 0)):
        if n.get("mode", 0) in (NEVER, BYPASS) or n["type"] in VIRTUAL:
            continue
        d = g.definition(n)
        if d is None:
            raise CanvasError(f"ComfyUI lacks the node {n['type']} ({n['id']})")
        inputs: dict[str, Any] = {}
        specs = dict(input_specs(d))
        for name, v in {**widget_values(n, d), **n.get("_set", {})}.items():
            if isinstance(v, str) and _spec_options(specs.get(name, [])).get("dynamicPrompts"):
                v = dynamic_prompt(v, rng)
            inputs[name] = {"__value__": v} if isinstance(v, list) else v
        for i, slot in enumerate(n.get("inputs") or []):
            src = g.resolve_input(n, i, set())
            if src is not None:
                inputs[slot["name"]] = [str(src[0]), src[1]]
        out[str(n["id"])] = {"inputs": inputs, "class_type": n["type"],
                             "_meta": {"title": n.get("title") or d.get("display_name") or n["type"]}}
    for node in out.values():  # wired to a node that isn't sent: dropped
        for k, v in list(node["inputs"].items()):
            if isinstance(v, list) and len(v) == 2 and v[0] not in out:
                del node["inputs"][k]
    return out


# ---------------------------------------------------------------- a job back into a workflow to edit
def _default(spec: list) -> Any:
    o, t = _spec_options(spec), _spec_type(spec)
    if "default" in o:
        return o["default"]
    if t == "COMBO":
        opts = spec[0] if isinstance(spec[0], list) else o.get("options") or []
        return opts[0] if opts else ""
    return {"INT": 0, "FLOAT": 0.0, "STRING": "", "BOOLEAN": False}.get(t)


def node_size(d: dict) -> list[int]:
    """Roughly the size ComfyUI's page gives a node: a row per socket or widget, more for a multiline text."""
    rows = len(input_specs(d)) + len(d.get("output") or [])
    tall = sum(1 for _, s in input_specs(d) if _spec_options(s).get("multiline"))
    return [320, 46 + 24 * rows + 80 * tall]


def to_workflow(graph: dict, defs: Defs) -> dict:
    """A workflow file for a job (the API format), its nodes laid out left to right in the order they run: what
    opens an image that carries only its job, or a job ComfyShelf made, on the canvas."""
    ids = {}
    for k in graph:  # the page's node ids are numbers
        ids[k] = int(k) if str(k).isdigit() else None
    nxt = max([i for i in ids.values() if i is not None] + [0])
    for k, v in ids.items():
        if v is None:
            nxt += 1
            ids[k] = nxt
    depth: dict[str, int] = {}

    def deep(k: str, seen: frozenset = frozenset()) -> int:
        if k in depth:
            return depth[k]
        srcs = [str(v[0]) for v in graph[k].get("inputs", {}).values()
                if isinstance(v, list) and len(v) == 2 and str(v[0]) in graph and str(v[0]) not in seen]
        depth[k] = 1 + max((deep(s, seen | {k}) for s in srcs), default=-1)
        return depth[k]

    for k in graph:
        deep(k)
    nodes, links, col_y = {}, [], {}
    for k, n in sorted(graph.items(), key=lambda kv: (depth[kv[0]], ids[kv[0]])):
        d = defs(n["class_type"])
        if d is None:
            raise CanvasError(f"ComfyUI lacks the node {n['class_type']} ({k})")
        size = node_size(d)
        x, y = depth[k] * 380, col_y.get(depth[k], 0)
        col_y[depth[k]] = y + size[1] + 60
        given = n.get("inputs", {})
        unwrap = lambda v: v["__value__"] if isinstance(v, dict) and "__value__" in v else v  # noqa: E731
        values = []
        for w in widgets(d):
            if w["prompt"]:
                v = given.get(w["input"])
                values.append(unwrap(v) if v is not None and not (isinstance(v, list) and len(v) == 2 and str(v[0]) in graph)
                              else _default(dict(input_specs(d))[w["input"]]))
            else:
                values.append("fixed" if w["name"] == "control_after_generate" else "image" if w["name"] == "upload" else "")
        wnames = {w["input"] for w in widgets(d) if w["prompt"]}
        ins = []
        for name, spec in input_specs(d):
            linked = isinstance(given.get(name), list) and len(given[name]) == 2 and str(given[name][0]) in graph
            if name in wnames and not linked:
                continue
            slot = {"name": name, "type": _spec_type(spec), "link": None}
            if name in wnames:
                slot["widget"] = {"name": name}
            ins.append(slot)
        outs = [{"name": (d.get("output_name") or d["output"])[i], "type": t, "links": [], "slot_index": i}
                for i, t in enumerate(d.get("output") or [])]
        nodes[k] = {"id": ids[k], "type": n["class_type"], "pos": [x, y], "size": size, "flags": {}, "order": depth[k], "mode": 0,
                    "inputs": ins, "outputs": outs, "properties": {"Node name for S&R": n["class_type"]}, "widgets_values": values}
        title = (n.get("_meta") or {}).get("title")
        if title and title != d.get("display_name") and title != n["class_type"]:
            nodes[k]["title"] = title
    for k, n in graph.items():
        for slot in nodes[k]["inputs"]:
            v = n.get("inputs", {}).get(slot["name"])
            if not (isinstance(v, list) and len(v) == 2 and str(v[0]) in nodes):
                continue
            src = nodes[str(v[0])]
            lid = len(links) + 1
            out = src["outputs"][int(v[1])] if int(v[1]) < len(src["outputs"]) else None
            links.append([lid, src["id"], int(v[1]), nodes[k]["id"], nodes[k]["inputs"].index(slot), out["type"] if out else "*"])
            slot["link"] = lid
            if out:
                out["links"].append(lid)
    return {"last_node_id": max([n["id"] for n in nodes.values()] + [0]), "last_link_id": len(links),
            "nodes": list(nodes.values()), "links": links, "groups": [], "config": {},
            "extra": {"ds": {"scale": 1, "offset": [40, 40]}}, "version": 0.4}
