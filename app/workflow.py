"""Edit an image's API graph into a new job, and fingerprint graphs to recognise duplicates.

The graph is the one ComfyUI embedded in the image (API format), so it can be sent back to
ComfyUI's /prompt as is. Edits stay minimal: the prompt, the size, the settings where the workflow
keeps them (any family, see anatomy.py), the model file, the seed, and a family's optional LoRAs
switched on or off.
"""
from __future__ import annotations

import hashlib
import json
import re

from . import families
from .anatomy import Anatomy
from .graph import Graph, Out, is_link

COSMETIC = {"SaveImage": ("filename_prefix",), "PreviewImage": ("filename_prefix",)}


def signature(graph: dict) -> str:
    """Fingerprint of everything that decides the output. Ignores node titles and file name prefixes,
    so the same job sent twice, or re-run from ComfyUI with the same settings, gets the same value."""
    g = {}
    for nid, n in graph.items():
        if not isinstance(n, dict) or "class_type" not in n:
            continue
        inp = dict(n.get("inputs", {}))
        for k in COSMETIC.get(n["class_type"], ()):
            inp.pop(k, None)
        g[str(nid)] = {"class_type": n["class_type"], "inputs": inp}
    return hashlib.sha256(json.dumps(g, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def remove_lora(g: Graph, nid: str) -> None:
    """Take a LoRA loader out of the chain, connecting its consumers to its inputs."""
    inp = g.node(nid).inputs
    if is_link(inp.get("model")):
        g.rewire(Out(nid, 0), inp["model"])
    if is_link(inp.get("clip")):  # LoraLoader also passes CLIP through, as output 1
        g.rewire(Out(nid, 1), inp["clip"])
    g.remove(nid)


def lora_node(a: Anatomy, lora: families.Lora) -> str | None:
    """The node loading this LoRA in a workflow's model chain, if any."""
    for nid in a.chain:
        name = str(a.nodes[nid]["inputs"].get("lora_name", ""))
        base = name.replace("\\", "/").rsplit("/", 1)[-1]
        if name and (base.lower() == lora.artifact.file.lower() or re.search(lora.artifact.alike, base, re.I)):
            return nid
    return None


def add_lora(g: Graph, after: str, lora_name: str, strength: float = 1.0) -> str:
    """A LoraLoaderModelOnly right after this node in the model chain."""
    n = g.add("LoraLoaderModelOnly", model=Out(after, 0), lora_name=lora_name, strength_model=strength)
    for other in g.nodes.values():
        if other is not g.nodes[n.id] and other.get("inputs", {}).get("model") == [after, 0]:
            other["inputs"]["model"] = n[0].link()
    return n.id


def toggle_loras(g: Graph, a: Anatomy, toggles: list[dict]) -> None:
    """Switch a family's optional LoRAs on or off: [{lora, file, on}] in the family's order. One that is
    switched on goes after the previous one of the list present in the chain (or the model loader)."""
    after = a.loader.node if a.loader else None
    for t in toggles:
        cur = lora_node(a, t["lora"])
        if t["on"] and not cur:
            if not after or not t["file"]:
                raise ValueError(f"can't add {t['lora'].label}: " + ("no model loader" if not after else "the LoRA isn't in ComfyUI"))
            after = add_lora(g, after, t["file"], t["lora"].strength)
        elif not t["on"] and cur:
            remove_lora(g, cur)
        elif cur:
            after = cur


def build(graph: dict, *, seed: int | None = None, settings: dict | None = None, model: str | None = None,
          model_loader: str | None = None, prompt: dict | None = None, size: tuple[int, int] | None = None,
          loras: list[dict] | None = None) -> dict:
    """A copy of the graph with these changes (None = keep). settings: {"cfg", "steps", "sampler",
    "scheduler", "guidance", "shift"}, each written where this workflow keeps it (see anatomy).
    prompt: {"positive": words, "negative": words} typed into the encoders; loras: see toggle_loras."""
    a = Anatomy(graph)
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
    if loras:  # last: it adds or removes nodes
        toggle_loras(gr, a, loras)
    return gr.api()
