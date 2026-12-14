"""Edit an image's API graph into a new job, and fingerprint graphs to recognise duplicates.

The graph is the one ComfyUI embedded in the image (API format), so it can be sent back to
ComfyUI's /prompt as is. Edits stay minimal: the prompt, the size, the settings where the workflow
keeps them (any family, see anatomy.py), the model file, the seed, and the LoRAs (added, removed, or their
strengths).
"""
from __future__ import annotations

import hashlib
import json

from .anatomy import Anatomy, Slot
from .graph import Graph, Out, is_link

# inputs that do not change the picture: where files are saved and under what name (ComfyShelf names every node's
# files itself, after the node's number: jobqueue.in_space), whatever node saves them
COSMETIC_ANY = ("filename_prefix",)


def _is_link(v, nodes: dict) -> bool:
    return isinstance(v, list) and len(v) == 2 and str(v[0]) in nodes and isinstance(v[1], int) and not isinstance(v[1], bool)


def _nodes(graph: dict) -> dict:
    return {str(k): v for k, v in graph.items() if isinstance(v, dict) and "class_type" in v}


def _fingerprints(nodes: dict, known: dict[str, str]):
    """node(id): a node's fingerprint (its class, its values, and the fingerprints of what feeds it), kept in known."""
    def value(v):
        if isinstance(v, bool) or v is None or isinstance(v, str):
            return v
        if isinstance(v, (int, float)):
            return int(v) if float(v).is_integer() else round(float(v), 9)
        if _is_link(v, nodes):
            return ["@", node(str(v[0])), v[1]]  # a link: the node it comes from, by what that node is
        if isinstance(v, list):
            return [value(x) for x in v]
        if isinstance(v, dict):
            return {str(k): value(x) for k, x in v.items()}
        return v

    def node(nid: str) -> str:
        if nid not in known:
            known[nid] = "loop"  # a workflow that feeds itself (ComfyUI refuses it): counted once, not forever
            n = nodes[nid]
            inp = {k: value(x) for k, x in (n.get("inputs") or {}).items() if k not in COSMETIC_ANY}
            known[nid] = hashlib.sha256(json.dumps({"c": n["class_type"], "i": inp}, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        return known[nid]

    return node


def _whole(prints) -> str:
    return hashlib.sha256(json.dumps(sorted(prints), separators=(",", ":")).encode()).hexdigest()


def signature(graph: dict) -> str:
    """Fingerprint of everything that decides the output, so the same job sent twice, or re-run from ComfyUI with
    the same settings, gets the same value however its workflow was written. Ignored: node titles, file name
    prefixes (on any node that saves files), the nodes' numbers (each node is known by its class, its values and what feeds it), and how a
    number is written (1 and 1.0 are one value)."""
    nodes = _nodes(graph)
    node = _fingerprints(nodes, {})
    return _whole(node(n) for n in nodes)


def _fed_by(nodes: dict, source: str) -> set[str]:
    """The node and every node its output reaches, directly or through others."""
    def links(v):
        if _is_link(v, nodes):
            yield str(v[0])
        elif isinstance(v, list):
            for x in v:
                yield from links(x)
        elif isinstance(v, dict):
            for x in v.values():
                yield from links(x)
    feeds = {nid: set(links(n.get("inputs") or {})) for nid, n in nodes.items()}
    out, grew = {source}, True
    while grew:
        grew = False
        for nid, ins in feeds.items():
            if nid not in out and ins & out:
                out.add(nid)
                grew = True
    return out


def signatures(built: dict, seeds: list[int], slot: Slot | None = None) -> list[str]:
    """signature() of a built graph with each of these seeds (what reseeded() makes), without working each whole
    graph out again: a seed changes its own node and the few it feeds; every other node's fingerprint is worked out
    once. A batch of images times a list of seeds is thousands of them. slot: where its seed is, when known."""
    slot = slot or Anatomy(built).slots.get("seed")
    if slot is None:
        raise ValueError("This workflow has no seed to change.")
    nodes = _nodes(built)
    same: dict[str, str] = {}
    node = _fingerprints(nodes, same)
    changing = _fed_by(nodes, str(slot.node))
    for nid in nodes:
        if nid not in changing:
            node(nid)
    same = {k: v for k, v in same.items() if k not in changing}  # (a node the seed's own feed back into: not kept)
    out = []
    for seed in seeds:
        seeded = {**nodes, str(slot.node): {**nodes[str(slot.node)], "inputs": {**nodes[str(slot.node)]["inputs"], slot.key: int(seed)}}}
        node = _fingerprints(seeded, dict(same))
        out.append(_whole(node(n) for n in seeded))
    return out


def remove_lora(g: Graph, nid: str) -> None:
    """Take a LoRA loader out of the chain, connecting its consumers to its inputs."""
    inp = g.node(nid).inputs
    if is_link(inp.get("model")):
        g.rewire(Out(nid, 0), inp["model"])
    if is_link(inp.get("clip")):  # LoraLoader also passes CLIP through, as output 1
        g.rewire(Out(nid, 1), inp["clip"])
    g.remove(nid)


def add_lora(g: Graph, after: str, lora_name: str, strength: float = 1.0, clip: float | None = None) -> str:
    """A LoRA loader right after this node in the model chain. With a clip strength, and a text encoder that travels
    with the model there, the loader takes both (LoraLoader); else the model only."""
    beside = clip_beside(g, after) if clip is not None else None
    if beside is None:
        n = g.add("LoraLoaderModelOnly", model=Out(after, 0), lora_name=lora_name, strength_model=strength)
    else:
        n = g.add("LoraLoader", model=Out(after, 0), clip=beside, lora_name=lora_name, strength_model=strength, strength_clip=clip)
    for other in g.nodes.values():
        if other is g.nodes[n.id]:
            continue
        for k, v in other.get("inputs", {}).items():
            if k == "model" and is_link(v) and str(v[0]) == str(after) and v[1] == 0:  # a link may name its node by number
                other["inputs"][k] = n[0].link()
            elif beside is not None and is_link(v) and str(v[0]) == beside.node and v[1] == beside.index:
                other["inputs"][k] = n[1].link()
    return n.id


def _num(v, default):
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else default


def _wired(a: Anatomy, v):
    """A value, or the number it comes from when it is wired from a node that only holds one (a primitive)."""
    if not is_link(v):
        return v
    src = a.nodes.get(str(v[0]), {}).get("inputs", {})
    held = [x for x in src.values() if isinstance(x, (int, float)) and not isinstance(x, bool)]
    return held[0] if len(src) == 1 and held else v


def loras_of(a: Anatomy) -> list[dict]:
    """The LoRAs in a workflow's model chain, the one next to the model first: node, name, strength (the model's)
    and clip (the text encoder's; None where the loader has none)."""
    out = []
    for nid in reversed(a.chain):
        inp = a.nodes[nid].get("inputs", {})
        if isinstance(inp.get("lora_name"), str) and inp["lora_name"]:
            out.append({"node": nid, "name": inp["lora_name"], "strength": _num(_wired(a, inp.get("strength_model")), 1.0),
                        "clip": _num(_wired(a, inp.get("strength_clip")), None)})
    return out


def clip_beside(g: Graph, nid: str | None) -> Out | None:
    """The text encoder that travels with the model at this node (a checkpoint's own, or what a LoRA loader passes
    on); None when the workflow loads its text encoder apart, where a LoRA changes the model only."""
    seen: set[str] = set()
    while nid and nid not in seen:
        seen.add(nid)
        n = g.nodes[nid]
        inp = n.get("inputs", {})
        if n["class_type"] == "LoraLoader" or "ckpt_name" in inp:
            return Out(nid, 1)
        nxt = inp.get("model")
        nid = str(nxt[0]) if is_link(nxt) else None
    return None


def set_loras(g: Graph, a: Anatomy, want: list[dict]) -> None:
    """The workflow's LoRAs made these: [{name, strength, clip}]. One already there keeps its node (only a strength
    that differs is written); the others are removed; a new one goes after the one before it in the list (or the
    model loader), with the text encoder too where it travels with the model and a clip strength is given."""
    left = loras_of(a)
    pairs = []
    for w in want:
        cur = next((h for h in left if h["name"] == w["name"]), None)
        if cur:
            left.remove(cur)
        pairs.append((w, cur))
    for h in left:
        remove_lora(g, h["node"])
    after = a.loader.node if a.loader else None
    for w, cur in pairs:
        strength, clip = float(w.get("strength", 1.0)), w.get("clip")
        if cur:
            inp = g.nodes[cur["node"]]["inputs"]
            if cur["strength"] != strength:
                inp["strength_model"] = strength
            if clip is not None and cur["clip"] is not None and cur["clip"] != float(clip):
                inp["strength_clip"] = float(clip)
            after = cur["node"]
        else:
            if not after:
                raise ValueError("This workflow has no model loader to add a LoRA to.")
            after = add_lora(g, after, w["name"], strength, None if clip is None else float(clip))


def reseeded(built: dict, seeds: list[int], slot: Slot | None = None) -> list[dict]:
    """A built graph once per seed, the seed alone changed: the same as build() for each, without working the graph
    out again (a batch of images times a list of seeds is hundreds of them). slot: where its seed is, when known."""
    slot = slot or Anatomy(built).slots.get("seed")
    if slot is None:
        raise ValueError("This workflow has no seed to change.")
    out = []
    for seed in seeds:
        g = dict(built)
        g[slot.node] = {**built[slot.node], "inputs": {**built[slot.node]["inputs"], slot.key: int(seed)}}  # only that node is new
        out.append(g)
    return out


def build(graph: dict, *, seed: int | None = None, settings: dict | None = None, model: str | None = None,
          model_loader: str | None = None, prompt: dict | None = None, size: tuple[int, int] | None = None,
          loras: list[dict] | None = None, anatomy: Anatomy | None = None) -> dict:
    """A copy of the graph with these changes (None = keep). settings: {"cfg", "steps", "sampler",
    "scheduler", "guidance", "shift"}, each written where this workflow keeps it (see anatomy).
    prompt: {"positive": words, "negative": words} typed into the encoders; loras: see set_loras. anatomy: the graph's,
    when it is known already."""
    a = anatomy or Anatomy(graph)
    gr = Graph(graph)
    g = gr.nodes
    if prompt is not None:
        a.set_prompt(g, "positive", prompt.get("positive"))
        if "negative" in prompt:
            a.set_prompt(g, "negative", prompt["negative"])
    if size:
        a.set_size(g, *size)
    if model is not None:
        a.set_model(g, model, model_loader)
    for name, val in (settings or {}).items():
        if val is not None:
            a.set(g, name, val)
    if seed is not None:
        a.set(g, "seed", int(seed))
    if loras is not None:  # last: it adds or removes nodes
        set_loras(gr, a, loras)
    return gr.api()
