"""Edit an image's API graph into a new job, and fingerprint graphs to recognise duplicates.

The graph is the one ComfyUI embedded in the image (API format), so it can be sent back to
ComfyUI's /prompt as is. Edits stay minimal: the prompt, the size, the settings where the workflow
keeps them (any family, see anatomy.py), the model file, the seed, and a family's optional LoRAs
switched on or off.
"""
from __future__ import annotations

import copy
import hashlib
import json
import re

from .anatomy import Anatomy
from .comfymeta import _is_link
from . import families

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


def _rewire(graph: dict, old: tuple[str, int], new: list) -> None:
    for n in graph.values():
        for k, v in n.get("inputs", {}).items():
            if _is_link(v) and str(v[0]) == old[0] and v[1] == old[1]:
                n["inputs"][k] = list(new)


def remove_lora(graph: dict, nid: str) -> None:
    """Take a LoRA loader out of the chain, connecting its consumers to its inputs."""
    inp = graph[nid]["inputs"]
    if _is_link(inp.get("model")):
        _rewire(graph, (nid, 0), inp["model"])
    if _is_link(inp.get("clip")):  # LoraLoader also passes CLIP through, as output 1
        _rewire(graph, (nid, 1), inp["clip"])
    del graph[nid]


def lora_node(a: Anatomy, lora: families.Lora) -> str | None:
    """The node loading this LoRA in a workflow's model chain, if any."""
    for nid in a.chain:
        name = str(a.nodes[nid]["inputs"].get("lora_name", ""))
        base = name.replace("\\", "/").rsplit("/", 1)[-1]
        if name and (base.lower() == lora.artifact.file.lower() or re.search(lora.artifact.alike, base, re.I)):
            return nid
    return None


def add_lora(graph: dict, after: str, lora_name: str, strength: float = 1.0) -> str:
    """A LoraLoaderModelOnly right after this node in the model chain."""
    ids = [int(k) for k in graph if str(k).isdigit()]
    new = str(max(ids + [0]) + 1)
    for n in graph.values():
        for k, v in n.get("inputs", {}).items():
            if isinstance(v, list) and len(v) == 2 and str(v[0]) == after and v[1] == 0 and k == "model":
                n["inputs"][k] = [new, 0]
    graph[new] = {"class_type": "LoraLoaderModelOnly", "inputs": {"model": [after, 0], "lora_name": lora_name, "strength_model": strength}}
    return new


def toggle_loras(graph: dict, a: Anatomy, toggles: list[dict]) -> None:
    """Switch a family's optional LoRAs on or off: [{lora, file, on}] in the family's order. One that is
    switched on goes after the previous one of the list present in the chain (or the model loader)."""
    after = a.loader.node if a.loader else None
    for t in toggles:
        cur = lora_node(a, t["lora"])
        if t["on"] and not cur:
            if not after or not t["file"]:
                raise ValueError(f"can't add {t['lora'].label}: " + ("no model loader" if not after else "the LoRA isn't in ComfyUI"))
            after = add_lora(graph, after, t["file"], t["lora"].strength)
        elif not t["on"] and cur:
            remove_lora(graph, cur)
        elif cur:
            after = cur


def build(graph: dict, *, seed: int | None = None, settings: dict | None = None, model: str | None = None,
          model_loader: str | None = None, prompt: dict | None = None, size: tuple[int, int] | None = None,
          loras: list[dict] | None = None) -> dict:
    """A copy of the graph with these changes (None = keep). settings: {"cfg", "steps", "sampler",
    "scheduler", "guidance", "shift"}, each written where this workflow keeps it (see anatomy).
    prompt: {"positive": words, "negative": words} typed into the encoders; loras: see toggle_loras."""
    a = Anatomy(graph)
    g = copy.deepcopy(graph)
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
        toggle_loras(g, a, loras)
    return g
