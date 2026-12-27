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

import json
import random
import re
from pathlib import Path
from typing import Any, Callable

Defs = Callable[[str], "dict | None"]

NEVER, BYPASS = 2, 4  # node modes: muted, bypassed
# nodes that live only on the page (PrimitiveString, PrimitiveInt... are real nodes ComfyUI runs)
VIRTUAL = {"Reroute", "PrimitiveNode", "Note", "MarkdownNote", "SetNode", "GetNode"}
# the types ComfyUI's own page makes a field for (its ComfyWidgets)
WIDGET_TYPES = {"INT", "FLOAT", "STRING", "BOOLEAN", "MARKDOWN", "COMBO", "IMAGEUPLOAD", "COLOR", "IMAGECOMPARE", "BOUNDING_BOX", "CHART", "GALLERIA",
                "PAINTER", "COMPOSITOR", "TEXTAREA", "CURVE", "RANGE", "VIDEO_EDIT", "RESOLUTION_PREVIEW", "BOUNDING_BOXES", "LIGHT_INFO_PREVIEW", "COLORS"}
# types that are always wired: never a pack's own field
SOCKETS = {"*", "MODEL", "CLIP", "VAE", "CONDITIONING", "LATENT", "IMAGE", "MASK", "AUDIO", "VIDEO", "SAMPLER", "SIGMAS", "NOISE",
           "GUIDER", "CONTROL_NET", "CLIP_VISION", "CLIP_VISION_OUTPUT", "STYLE_MODEL", "UPSCALE_MODEL"}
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


DYNAMIC_COMBO = "COMFY_DYNAMICCOMBO_V3"  # a list whose choice adds its own inputs (named "list.input")
from .graph import UPLOADS as UPLOADS_OF  # noqa: E402 - one list: what the canvas offers is what a job is checked against


def _is_widget(spec: list) -> bool:
    t, o = _spec_type(spec), _spec_options(spec)
    if o.get("forceInput"):
        return False
    return t in WIDGET_TYPES or t == DYNAMIC_COMBO or bool(o.get("socketless")) or bool(o.get("widgetType"))


def _combo_keys(spec: list) -> list[str]:
    return [str(x.get("key")) for x in _spec_options(spec).get("options") or []]


def _add(out: list, name: str, spec: list, values: list | None, prefix: str, picks: dict | None = None) -> None:
    """A widget (and the page's own ones it brings: control after generate, upload) and, for a dynamic combo,
    the inputs of its current choice (picks: a job's choices, by input name, when there are no values)."""
    t, o = _spec_type(spec), _spec_options(spec)
    full = prefix + name
    out.append({"name": full, "input": full, "prompt": True, "spec": spec})
    control = o.get("control_after_generate")
    if t == "INT" and control is None:
        control = full in ("seed", "noise_seed")
    if control and t in ("INT", "FLOAT", "COMBO"):
        out.append({"name": "control_after_generate", "input": None, "prompt": False, "control_of": full,
                    "default": control if isinstance(control, str) else "randomize"})
        if t == "COMBO":
            out.append({"name": "control_filter_list", "input": None, "prompt": False})
    if t == "COMBO" and any(o.get(u) for u in UPLOADS_OF):
        out.append({"name": "upload", "input": None, "prompt": False})
    if t == DYNAMIC_COMBO:
        at = len(out) - 1
        keys = _combo_keys(spec)
        chosen = (values[at] if values is not None and at < len(values) else (picks or {}).get(full)
                  or o.get("default", keys[0] if keys else None))
        choice = next((x for x in o.get("options") or [] if str(x.get("key")) == str(chosen)), None)
        for part in ("required", "optional"):
            for k, sub in ((choice or {}).get("inputs") or {}).get(part, {}).items():
                if _is_widget(sub):
                    _add(out, k, sub, values, full + ".", picks)


# node types whose widgets the page's own code makes (3D viewers, a webcam, editors...): as the page made them
# (tools/page_widgets.py, from CI)
PAGE_WIDGETS: dict[str, list[dict]] = json.loads((Path(__file__).parent / "page_widgets.json").read_text()) \
    if (Path(__file__).parent / "page_widgets.json").exists() else {}


def widgets(d: dict, values: list | None = None, picks: dict | None = None) -> list[dict]:
    """The widgets ComfyUI's page makes for a node, in order: {name, input (the input it sets, if any), prompt
    (sent in a job), spec}. widgets_values in a workflow file follow this order. A dynamic combo's widgets
    depend on its choice: read from values (a node's widgets_values) when given, else from picks (a job's inputs,
    by name), else its default."""
    page = PAGE_WIDGETS.get(d.get("name", ""))
    if page is not None:
        specs = dict(input_specs(d))
        return [{"name": w["name"], "input": w["name"] if w["sent"] else None,  # as the page: its buttons' values too
                 "prompt": w["sent"], "spec": specs.get(w["name"]), "page": w["type"]} for w in page]
    out: list[dict] = []
    for name, spec in input_specs(d):
        if _is_widget(spec):
            _add(out, name, spec, values, "", picks)
    return out


def with_own(ws: list[dict], d: dict, names: list[str]) -> list[dict]:
    """A layout with these inputs as fields too, each at its place among the node's inputs."""
    specs = input_specs(d)
    at = {name: i for i, (name, _) in enumerate(specs)}
    out = list(ws)
    for name in names:
        # before the first field of an input after it (a field the page adds beside another stays with it)
        before = next((i for i, w in enumerate(out) if w["input"] and at.get(w["input"].split(".")[0], -1) > at[name]), len(out))
        out.insert(before, {"name": name, "input": name, "prompt": True, "spec": dict(specs)[name], "own": True})
    return out


def own_fields(d: dict, made: set[str]) -> list[str]:
    """The inputs of a node that a pack's own page code must make fields for: their type is one that no node gives
    (made: every type a node of this engine gives), so nothing could be wired to them."""
    must = (d.get("input") or {}).get("required") or {}  # an optional one of such a type is usually given by a pack that is not installed
    return [name for name, spec in _own(d) if name in must and _spec_type(spec).isidentifier() and _spec_type(spec) not in made]


def _own(d: dict) -> list[tuple[str, list]]:
    """The inputs of a node that may be fields of a pack's own."""
    return [] if d.get("name") in PAGE_WIDGETS else [
        (name, spec) for name, spec in input_specs(d) if not _is_widget(spec) and not _spec_options(spec).get("forceInput")
        and _spec_type(spec) not in SOCKETS and not _spec_type(spec).startswith("COMFY_")]


def gives(defs: dict) -> set[str]:
    """Every type the nodes of an engine give."""
    return {t for d in defs.values() for o in d.get("output") or [] if isinstance(o, str) for t in o.split(",")}


def laid(n: dict, d: dict) -> list[dict]:
    """The fields of a node in a workflow file (widgets), with those a pack's own page code makes (a type only the
    pack knows). The file tells them: it has a value more for each, and does not list them among the node's sockets."""
    vals = n.get("widgets_values")
    if isinstance(vals, dict):
        return with_own(widgets(d), d, [name for name, _ in _own(d) if name in vals])
    ws = widgets(d, vals if isinstance(vals, list) else None)
    if not isinstance(vals, list) or len(vals) <= len(ws):
        return ws
    sockets = {x.get("name") for x in n.get("inputs") or [] if not x.get("widget")}
    own = [name for name, _ in _own(d) if name not in sockets]
    return with_own(ws, d, own) if own and len(ws) + len(own) <= len(vals) else ws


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
def dynamic_inputs(graph: dict, defs: Defs) -> list[tuple[str, str]]:
    """The (node, input) of a job (API format) whose text is a dynamic prompt ({a|b}) where the node's input takes one,
    as ComfyUI's page treats them: what dynamic_resolved picks among for each job."""
    out = []
    for nid, n in graph.items():
        specs = dict(input_specs(defs(n.get("class_type")) or {})) if isinstance(n, dict) else {}
        for name, v in ((n.get("inputs") or {}).items() if isinstance(n, dict) else ()):
            if isinstance(v, str) and "{" in v and _spec_options(specs.get(name, [])).get("dynamicPrompts"):
                out.append((nid, name))
    return out


def dynamic_resolved(graph: dict, places: list[tuple[str, str]], rng: random.Random) -> dict:
    """The job with each of those texts resolved (a {a|b} choice made); the nodes changed are copies."""
    if not places:
        return graph
    out = dict(graph)
    for nid, name in places:
        out[nid] = {**out[nid], "inputs": {**out[nid]["inputs"], name: dynamic_prompt(out[nid]["inputs"][name], rng)}}
    return out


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


SUB_IN, SUB_OUT = -10, -20  # a subgraph's input and output nodes (links from its inputs, to its outputs)


def subgraphs(wf: dict) -> dict[str, dict]:
    """Every subgraph definition in a workflow (nested ones too), by id."""
    out: dict[str, dict] = {}

    def collect(w: dict) -> None:
        for s in (w.get("definitions") or {}).get("subgraphs") or []:
            if s.get("id") not in out:
                out[s["id"]] = s
                collect(s)
    collect(wf)
    return out


def _sets_widget(sub: dict, k: int) -> bool:
    """A subgraph's input k feeds a widget inside (an input with a widget): it shows as a widget on instances."""
    inner = {n["id"]: n for n in sub.get("nodes") or []}
    for l in _links(sub).values():
        if l["origin_id"] == SUB_IN and l["origin_slot"] == k:
            slots = (inner.get(l["target_id"]) or {}).get("inputs") or []
            if l["target_slot"] < len(slots) and slots[l["target_slot"]].get("widget"):
                return True
    return False


def _promoted(n: dict, sub: dict, values: list) -> tuple[dict, dict]:
    """An instance's widget values: by subgraph input name, and by inner node id and widget. The page keeps them
    in the order of properties.proxyWidgets ([node id, widget]; "-1": the instance's own input), or else in the
    order of the subgraph's inputs that set a widget."""
    by_input: dict = {}
    inner: dict[str, dict] = {}
    proxies = (n.get("properties") or {}).get("proxyWidgets")
    if isinstance(proxies, list) and proxies:
        for i, p in enumerate(proxies):
            if i >= len(values) or values[i] is None or not isinstance(p, list) or len(p) < 2:
                continue
            if str(p[0]) == "-1":
                by_input[p[1]] = values[i]
            else:
                inner.setdefault(str(p[0]), {})[p[1]] = values[i]
        return by_input, inner
    for k, s in enumerate(sub.get("inputs") or []):
        at = promoted_index(sub, k)
        if 0 <= at < len(values) and values[at] is not None:
            by_input[s.get("name")] = values[at]
    return by_input, inner


def _with_promoted(n: dict, sub: dict, own: dict) -> list:
    """A nested instance's widget values with some set from the instance holding it."""
    values = list(n.get("widgets_values") or []) if isinstance(n.get("widgets_values"), list) else []
    proxies = (n.get("properties") or {}).get("proxyWidgets")
    places = ([(i, p[1]) for i, p in enumerate(proxies) if isinstance(p, list) and len(p) > 1] if isinstance(proxies, list) and proxies
              else [(promoted_index(sub, k), s.get("name")) for k, s in enumerate(sub.get("inputs") or [])])
    for i, name in places:
        if i >= 0 and name in own:
            values += [None] * (i + 1 - len(values))
            values[i] = own[name]
    return values


def promoted_index(sub: dict, k: int) -> int:
    """Where an instance keeps the value of the subgraph's input k (-1: not a widget)."""
    if not _sets_widget(sub, k):
        return -1
    return sum(1 for i in range(k) if _sets_widget(sub, i))


def flatten(wf: dict) -> dict:
    """The workflow with its subgraphs opened up, as ComfyUI's page runs them: each instance's nodes in its
    place (ids "instance:node", nested the same way), its inputs and outputs as reroutes in between (an input
    nothing feeds gives its widget value). A muted or bypassed instance stays one node (it runs as one)."""
    defs = subgraphs(wf)
    nodes: list[dict] = []
    links: list[dict] = []
    ids = iter(range(1, 1 << 62))

    def scope(w: dict, path: tuple, host: str | None, chain: tuple, overrides: dict | None = None, inside: str | None = None) -> None:
        P = lambda nid: ":".join([*path, str(nid)])  # noqa: E731
        lk = _links(w)
        flat = {lid: next(ids) for lid in lk}
        opened = {n["id"]: defs[n["type"]] for n in w.get("nodes") or []
                  if n.get("type") in defs and n.get("mode", 0) not in (NEVER, BYPASS)}

        def relink(slots: list | None, many: bool) -> list:
            out = []
            for s in slots or []:
                s = dict(s)
                if many:
                    s["links"] = [flat[x] for x in s.get("links") or [] if x in flat]
                elif s.get("link") is not None:
                    s["link"] = flat.get(s["link"])
                out.append(s)
            return out

        for n in w.get("nodes") or []:
            sub = opened.get(n["id"])
            own = (overrides or {}).get(str(n["id"]))
            if own and sub is None:  # this instance's own value for one of the node's widgets (promoted onto it)
                if n["type"] == "PrimitiveNode":
                    n = {**n, "widgets_values": [own.get("value", (n.get("widgets_values") or [None])[0]), *(n.get("widgets_values") or [])[1:]]}
                else:
                    n = {**n, "_set": {**n.get("_set", {}), **own}}
            elif own:
                n = {**n, "widgets_values": _with_promoted(n, sub, own)}
            if sub is None:
                nodes.append({**n, "id": P(n["id"]), "inputs": relink(n.get("inputs"), False), "outputs": relink(n.get("outputs"), True),
                              "_order": (*chain, n.get("order", 0)), **({"_in": inside} if inside else {})})
                continue
            if sub["id"] in [c for c in chain if isinstance(c, str)]:
                raise CanvasError(f"The subgraph {sub.get('name') or sub['id']} contains itself.")
            me, ins = P(n["id"]), n.get("inputs") or []
            values = n.get("widgets_values") if isinstance(n.get("widgets_values"), list) else []
            by_input, inner = _promoted(n, sub, values)
            for i, s in enumerate(sub.get("inputs") or []):
                # the instance lists an input when linked (the page leaves out the others); its value, if the input
                # sets a widget inside, is in its widgets_values by the order of such inputs in the subgraph
                host_in = next((h for h in ins if h.get("name") == s.get("name")), {})
                io = {"id": f"{me}:in:{i}", "type": "Reroute", "mode": 0, "_io": True, "inputs": [{"name": "", "type": s.get("type"), "link": None}],
                      "outputs": [{"name": "", "type": s.get("type"), "links": []}], "_order": (*chain, n.get("order", 0), "")}
                if host_in.get("link") is None and by_input.get(s.get("name")) is not None:
                    io["_value"], io["_name"] = by_input[s.get("name")], s.get("label") or s.get("name")
                nodes.append(io)
            for i, s in enumerate(sub.get("outputs") or []):
                nodes.append({"id": f"{me}:out:{i}", "type": "Reroute", "mode": 0, "_io": True, "inputs": [{"name": "", "type": s.get("type"), "link": None}],
                              "outputs": [{"name": "", "type": s.get("type"), "links": []}], "_order": (*chain, n.get("order", 0), "~")})
            # the nodes inside keep the outermost instance's name (a template's box: what the job is, in the Queue)
            scope(sub, (*path, str(n["id"])), me, (*chain, n.get("order", 0), sub["id"]), inner, inside or n.get("title") or sub.get("name"))

        here = {n["id"]: n for n in w.get("nodes") or []}

        def io_slot(nid, slot: int, side: str) -> int:
            """An instance's slot as its subgraph's input or output: by name, since an instance lists only the inputs
            that are linked or shown (its slot 8 can be the subgraph's input 9)."""
            mine = (here[nid].get(side) or [])
            name = mine[slot].get("name") if slot < len(mine) else None
            theirs = [x.get("name") for x in opened[nid].get(side) or []]
            return theirs.index(name) if name in theirs else slot

        for l in lk.values():
            o, t = l["origin_id"], l["target_id"]
            src = (f"{host}:in:{l['origin_slot']}", 0) if o == SUB_IN else (f"{P(o)}:out:{io_slot(o, l['origin_slot'], 'outputs')}", 0) if o in opened \
                else (P(o), l["origin_slot"])
            dst = (f"{host}:out:{l['target_slot']}", 0) if t == SUB_OUT else (f"{P(t)}:in:{io_slot(t, l['target_slot'], 'inputs')}", 0) if t in opened \
                else (P(t), l["target_slot"])
            links.append({"id": flat[l["id"]], "origin_id": src[0], "origin_slot": src[1], "target_id": dst[0], "target_slot": dst[1], "type": l.get("type")})

    scope(wf, (), None, ())
    by_id = {n["id"]: n for n in nodes}
    for l in links:  # the instances' input and output reroutes get their links
        s, t = by_id.get(l["origin_id"]), by_id.get(l["target_id"])
        if s and s.get("_io"):
            s["outputs"][0]["links"].append(l["id"])
        if t and t.get("_io"):
            t["inputs"][0]["link"] = l["id"]
    return {**wf, "nodes": nodes, "links": links}


class _Graph:
    def __init__(self, wf: dict, defs: Defs):
        if (wf.get("extra") or {}).get("groupNodes"):
            raise CanvasError("Group nodes are not supported. Convert the group node to a subgraph in ComfyUI.")
        wf = flatten(wf)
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
            raise CanvasError(f"The links form a loop at node {n['id']}.")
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
                raise CanvasError(f"The Get node {n['id']} has no Set node named {name}.")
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
    vals = n.get("widgets_values")
    ws = laid(n, d)
    if isinstance(vals, dict):  # some packs save them by name
        return {w["input"]: vals[w["name"]] for w in ws if w["prompt"] and w["name"] in vals}
    vals = vals or []
    while len(vals) > len(ws) and vals[-1] is None:  # a display the page adds after the fields (Load Audio's player): never sent
        vals = vals[:-1]
    if len(vals) < len(ws):
        # saved before the node had its last fields (an older ComfyUI): as the page does, each value goes to its
        # widget in order and the fields after them keep their defaults
        vals = [*vals, *(w["default"] if "default" in w else _default(w["spec"]) if w.get("spec") else None for w in ws[len(vals):])]
    if len(vals) != len(ws):
        # a pack's page code made other widgets: reading them by position would send wrong values
        raise CanvasError(f"The node {n['type']} ({n['id']}) has {len(vals)} values for {len(ws)} fields. ComfyShelf cannot run this node. Open the workflow in ComfyUI.")
    return {w["input"]: v for w, v in zip(ws, vals) if w["prompt"]}


def _primitives(g: _Graph) -> None:
    """A Primitive node (or a subgraph's input with a value) sets the widgets it's wired to (what the page does before queueing)."""
    for p in g.nodes.values():
        if "_value" in p:  # a subgraph's input nothing feeds: the instance's widget value
            value = p["_value"]
        elif p["type"] != "PrimitiveNode" or p.get("mode", 0) == NEVER:
            continue
        else:
            value = (p.get("widgets_values") or [None])[0]
        for out in p.get("outputs") or []:
            for lid in out.get("links") or []:
                link = g.links.get(lid)
                target = g.nodes.get(link["target_id"]) if link else None
                if not target:
                    continue
                if target.get("_io"):  # into a subgraph inside (its nodes come later in the list)
                    target["_value"], target["_name"] = value, p.get("_name")
                    continue
                slot = (target.get("inputs") or [])[link["target_slot"]]
                name = (slot.get("widget") or {}).get("name") or slot.get("name")
                target.setdefault("_set", {})[name] = value
                if p.get("_name"):  # a setting the box shows, by its name there: the job says so (facts.py)
                    target.setdefault("_offered", {})[name] = p["_name"]


def gguf_loaders(job: dict, defs: Defs | None = None) -> None:
    """A loader given a GGUF file becomes the GGUF loader of its kind, and back (loading.ggufs): a template's model
    setting takes a .gguf file like any other."""
    from . import loading
    loading.ggufs(job)


def to_api(workflow: dict, defs: Defs, rng: random.Random = random) -> dict:
    """The job a workflow file makes, as ComfyUI's page would send it."""
    g = _Graph(workflow, defs)
    _primitives(g)
    out: dict[str, dict] = {}
    for n in sorted(g.nodes.values(), key=lambda n: n["_order"]):
        if n.get("mode", 0) in (NEVER, BYPASS) or n["type"] in VIRTUAL:
            continue
        d = g.definition(n)
        if d is None:
            raise CanvasError(f"The node {n['type']} is not installed.")
        inputs: dict[str, Any] = {}
        specs = dict(input_specs(d))
        for name, v in {**widget_values(n, d), **n.get("_set", {})}.items():
            if isinstance(v, str) and _spec_options(specs.get(name, [])).get("dynamicPrompts"):
                v = dynamic_prompt(v, rng)
            if _spec_type(specs.get(name, [])) == "CURVE" and v is not None:  # as the page sends a curve
                v = {"__type__": "CURVE", "__value__": v}
            inputs[name] = {"__value__": v} if isinstance(v, list) else v
        for i, slot in enumerate(n.get("inputs") or []):
            src = g.resolve_input(n, i, set())
            if src is not None:
                inputs[slot["name"]] = [str(src[0]), src[1]]
        pack = {k: v for k, v in (n.get("properties") or {}).items() if k in ("cnr_id", "aux_id", "ver") and isinstance(v, str)}
        out[str(n["id"])] = {"inputs": inputs, "class_type": n["type"],
                             "_meta": {"title": n.get("title") or d.get("display_name") or n["type"], **pack, **({"in": n["_in"]} if n.get("_in") else {}),
                                       **({"set": n["_offered"]} if n.get("_offered") else {})}}
    for node in out.values():  # wired to a node that isn't sent: dropped
        for k, v in list(node["inputs"].items()):
            if isinstance(v, list) and len(v) == 2 and v[0] not in out:
                del node["inputs"][k]
    gguf_loaders(out, defs)
    return out


# ---------------------------------------------------------------- output nodes: where their files go
# A node that saves files has a filename prefix. ComfyShelf files what a job makes itself (jobqueue.in_space), so
# the prefix is not the creator's to set: an output node has the attributes given at creation instead (collection,
# tags... app/attributes/creation.py), all optional, kept in the workflow file among the node's properties
# (ComfyUI's own page leaves them alone).
LABELS, PREFIX, PLAIN = "comfyshelf", "filename_prefix", "ComfyShelf"


def saves(d: dict | None) -> bool:
    """A node that saves files (it names them with a prefix)."""
    return d is not None and _spec_type(dict(input_specs(d)).get(PREFIX) or []) == "STRING"


def clean_values(p: Any) -> dict:
    """An output node's values as given: those of attributes given at creation that have one."""
    from .attributes import creation
    return creation.clean(p)


def output_values(workflow: dict) -> dict[str, dict]:
    """The values of a workflow's output nodes that have any, by the id each has in the job."""
    out = {}
    for n in flatten(workflow).get("nodes") or []:
        got = clean_values((n.get("properties") or {}).get(LABELS))
        if n.get("mode", 0) not in (NEVER, BYPASS) and got:
            out[str(n["id"])] = got
    return out


def file_outputs(workflow: dict, defs: Defs, given: dict | None = None) -> dict:
    """A workflow to show: its output nodes' prefixes plain (a job ComfyShelf ran carries its own filing there),
    and, with given (the values of the image the workflow comes from), their attributes set to them."""
    wf = json.loads(json.dumps(workflow))
    for n in [*(wf.get("nodes") or []), *(x for sub in subgraphs(wf).values() for x in sub.get("nodes") or [])]:
        d = defs(n.get("type")) if isinstance(n.get("type"), str) else None
        if not saves(d):
            continue
        values = n.get("widgets_values")
        if isinstance(values, list):
            at = next((i for i, w in enumerate(laid(n, d)) if w["input"] == PREFIX), None)
            if at is not None and at < len(values) and isinstance(values[at], str):
                values[at] = PLAIN
        if given is not None:
            got = clean_values(given)
            props = {k: v for k, v in (n.get("properties") or {}).items() if k != LABELS}
            if got:
                props[LABELS] = got
            n["properties"] = props
    return wf


# ---------------------------------------------------------------- a job back into a workflow to edit
def _default(spec: list) -> Any:
    o, t = _spec_options(spec), _spec_type(spec)
    if "default" in o:
        return o["default"]
    if t == "COMBO":
        opts = spec[0] if isinstance(spec[0], list) else o.get("options") or []
        return opts[0] if opts else ""
    if t == DYNAMIC_COMBO:  # its first choice, as the page picks it
        first = (o.get("options") or [{}])[0]
        return first.get("key", "") if isinstance(first, dict) else first
    return {"INT": 0, "FLOAT": 0.0, "STRING": "", "BOOLEAN": False}.get(t)


def node_size(d: dict) -> list[int]:
    """Roughly the size ComfyUI's page gives a node: a row per socket or widget, more for a multiline text."""
    rows = len(input_specs(d)) + len(d.get("output") or [])
    tall = sum(1 for _, s in input_specs(d) if _spec_options(s).get("multiline"))
    return [320, 46 + 24 * rows + 80 * tall]


def _grown(name: str, spec: list, given: dict) -> list[dict]:
    """A growing list's sockets: as many as the template's least, or as the job gives (its names in the template's
    order), each with the template's type."""
    tpl = _spec_options(spec).get("template") or {}
    specs = [*((tpl.get("input") or {}).get("required") or {}).items(), *((tpl.get("input") or {}).get("optional") or {}).items()]
    names = tpl.get("names") or [f"{tpl.get('prefix', '')}{i}" for i in range(64)]
    if len(specs) != 1:
        return []
    typ = _spec_type(specs[0][1])
    used = [i for i, n in enumerate(names) if f"{name}.{n}" in given]
    count = max([int(tpl.get("min") or 1)] + [i + 1 for i in used])
    return [{"name": f"{name}.{n}", "type": typ, "link": None} for n in names[:count]]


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
            raise CanvasError(f"The node {n['class_type']} is not installed.")
        size = node_size(d)
        x, y = depth[k] * 380, col_y.get(depth[k], 0)
        col_y[depth[k]] = y + size[1] + 60
        given = n.get("inputs", {})
        unwrap = lambda v: v["__value__"] if isinstance(v, dict) and "__value__" in v else v  # noqa: E731
        values = []
        picks = {k: unwrap(v) for k, v in given.items() if isinstance(v, str)}  # a dynamic combo's choice: its own fields
        layout = widgets(d, None, picks)
        wired = {k for k, v in given.items() if isinstance(v, list) and len(v) == 2 and str(v[0]) in graph}
        layout = with_own(layout, d, [name for name, _ in _own(d) if name in given and name not in wired])  # a value and no wire: a pack's own field
        for w in layout:
            if w["prompt"]:
                v = given.get(w["input"])
                values.append(unwrap(v) if v is not None and not (isinstance(v, list) and len(v) == 2 and str(v[0]) in graph)
                              else _default(w["spec"]) if w["spec"] is not None else "")  # (a dynamic list's own fields are in no definition's list; a field the page makes itself, a 3D view, has no definition: empty)
            else:
                values.append("fixed" if w["name"] == "control_after_generate" else "image" if w["name"] == "upload" else "")
        wnames = {w["input"] for w in layout if w["prompt"]}
        ins = []
        for name, spec in [*input_specs(d), *((w["input"], w["spec"]) for w in layout if w["prompt"] and "." in w["input"])]:
            if _spec_type(spec) == "COMFY_AUTOGROW_V3":  # a growing list: a socket each (values.a, values.b...), as the page
                ins += _grown(name, spec, given)
                continue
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


# ---------------------------------------------------------------- comparing jobs
def diff_jobs(mine: dict, page: dict, wf: dict) -> list[str]:
    """How two jobs for a workflow differ, input by input (a node's wildcard text, random, isn't compared)."""
    wild = {str(n["id"]) for n in wf.get("nodes") or [] if any(isinstance(v, str) and "{" in v for v in (n.get("widgets_values") or []) if not isinstance(n.get("widgets_values"), dict))}
    out = []
    for k in sorted(set(mine) | set(page)):
        if k not in mine or k not in page:
            out.append(f"node {k}: {'only on the page' if k in page else 'only here'}")
            continue
        if mine[k]["class_type"] != page[k]["class_type"]:
            out.append(f"node {k}: {mine[k]['class_type']} vs {page[k]['class_type']}")
            continue
        a, b = mine[k]["inputs"], page[k]["inputs"]
        for name in sorted(set(a) | set(b)):
            x, y = a.get(name), b.get(name)
            if isinstance(x, list) and isinstance(y, list):
                x, y = [str(x[0]), x[1]], [str(y[0]), y[1]]
            if x != y and not (k in wild and isinstance(y, str)):
                out.append(f"{page[k]['class_type']} ({k}) {name}: {x!r} here, {y!r} on the page")
    return out
