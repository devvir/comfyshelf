"""Edit an image's API graph into a new job, and fingerprint graphs to recognise duplicates.

The graph is the one ComfyUI embedded in the image (API format), so it can be sent back to
ComfyUI's /prompt as is. Edits stay minimal: the sampler's settings, the checkpoint, the seed,
and the DMD2 LoRA added or removed.
"""
from __future__ import annotations

import copy
import hashlib
import json
import re

from .comfymeta import SAMPLER_TYPES, _is_link

COSMETIC = {"SaveImage": ("filename_prefix",), "PreviewImage": ("filename_prefix",)}
DMD2 = re.compile(r"dmd2", re.I)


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


def sampler_id(graph: dict) -> str:
    ks = sorted((k for k, n in graph.items() if isinstance(n, dict) and n.get("class_type") in SAMPLER_TYPES), key=lambda x: (len(x), x))
    if not ks:
        raise ValueError("no KSampler in this image's workflow")
    return ks[0]


def model_chain(graph: dict, sid: str) -> list[str]:
    """Node ids from the sampler's model input back to the loader (sampler side first)."""
    out, seen = [], set()
    cur = graph[sid]["inputs"].get("model")
    while _is_link(cur) and str(cur[0]) not in seen:
        nid = str(cur[0])
        seen.add(nid)
        out.append(nid)
        inp = graph[nid].get("inputs", {})
        if any(isinstance(inp.get(k), str) for k in ("ckpt_name", "unet_name")):
            break
        cur = inp.get("model")
    return out


def loader_id(graph: dict, sid: str) -> str | None:
    for nid in model_chain(graph, sid):
        if isinstance(graph[nid]["inputs"].get("ckpt_name"), str):
            return nid
    return None


def lora_nodes(graph: dict, sid: str) -> list[str]:
    return [nid for nid in model_chain(graph, sid) if isinstance(graph[nid]["inputs"].get("lora_name"), str)]


def dmd2_node(graph: dict, sid: str) -> str | None:
    return next((nid for nid in lora_nodes(graph, sid) if DMD2.search(graph[nid]["inputs"]["lora_name"])), None)


def _set_value(graph: dict, nid: str, key: str, value) -> None:
    """Set a sampler input; when it comes from another node (a seed or primitive node), set it there."""
    inp = graph[nid]["inputs"]
    v = inp.get(key)
    if _is_link(v):
        up = graph[str(v[0])]["inputs"]
        for k in (key, "seed", "noise_seed", "value", "int", "float"):
            if k in up and not _is_link(up[k]):
                up[k] = value
                return
        raise ValueError(f"can't change {key}: it comes from a {graph[str(v[0])]['class_type']} node")
    inp[key] = value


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


def add_lora_after_loader(graph: dict, loader: str, lora_name: str, strength: float = 1.0) -> str:
    ids = [int(k) for k in graph if str(k).isdigit()]
    new = str(max(ids + [0]) + 1)
    _rewire(graph, (loader, 0), [new, 0])
    graph[new] = {"class_type": "LoraLoaderModelOnly", "inputs": {"model": [loader, 0], "lora_name": lora_name, "strength_model": strength}}
    return new


def build(graph: dict, *, seed: int | None = None, model: str | None = None, cfg: float | None = None,
          steps: int | None = None, sampler: str | None = None, scheduler: str | None = None,
          dmd2: bool | None = None, dmd2_lora: str | None = None) -> dict:
    """A copy of the graph with these settings changed (None = keep)."""
    g = copy.deepcopy(graph)
    sid = sampler_id(g)
    if dmd2 is not None:
        cur = dmd2_node(g, sid)
        if dmd2 and not cur:
            ld = loader_id(g, sid)
            if not ld or not dmd2_lora:
                raise ValueError("can't add DMD2: no checkpoint loader in the workflow or no DMD2 LoRA in ComfyUI")
            add_lora_after_loader(g, ld, dmd2_lora)
        elif not dmd2 and cur:
            remove_lora(g, cur)
    if model is not None:
        ld = loader_id(g, sid)
        if not ld:
            raise ValueError("this workflow doesn't load a checkpoint, so the model can't be changed here")
        g[ld]["inputs"]["ckpt_name"] = model
    if seed is not None:
        _set_value(g, sid, "seed" if "seed" in g[sid]["inputs"] else "noise_seed", int(seed))
    for key, val in (("cfg", cfg), ("steps", steps), ("sampler_name", sampler), ("scheduler", scheduler)):
        if val is not None:
            _set_value(g, sid, key, val)
    return g
