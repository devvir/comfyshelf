"""Read ComfyUI generation metadata from PNG files.

ComfyUI's SaveImage writes two text chunks:
  "prompt"   - the executed graph in API format: {node_id: {"class_type": ..., "inputs": {...}}}
               where an input is either a literal value or a link [source_node_id, output_index]
  "workflow" - the editor's UI graph (positions, groups...). Not needed for parsing.

We walk the API graph backwards from the (single) KSampler:
  model    -> through LoRA / IPAdapter / patch nodes until a checkpoint or UNet loader
  positive -> through ControlNet / conditioning nodes until a CLIPTextEncode(SDXL)
  negative -> same, following the "negative" side
Text inputs that are themselves links (e.g. Concatenate Text) are resolved too.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any

from PIL import Image, PngImagePlugin

# big workflows can exceed Pillow's default 1 MB text-chunk limit
PngImagePlugin.MAX_TEXT_CHUNK = 64 * 1024 * 1024
PngImagePlugin.MAX_TEXT_MEMORY = 256 * 1024 * 1024

SAMPLER_TYPES = ("KSampler", "KSamplerAdvanced")
CONDITIONING_FOLLOW = ("conditioning", "conditioning_1", "conditioning_to", "conditioning_from", "cond")
STRING_KEYS = ("text", "value", "string", "prompt", "STRING", "text_a", "string_a")


class ParseError(Exception):
    pass


def read_png(path: str | Path) -> tuple[dict | None, str | None, int, int]:
    """Return (api_graph or None, raw workflow json or None, width, height)."""
    with Image.open(path) as im:
        info = dict(im.info)
        w, h = im.size
    graph = None
    raw = info.get("prompt")
    if raw:
        try:
            graph = json.loads(raw)
        except (TypeError, ValueError):
            graph = None
    return graph, info.get("workflow"), w, h


def _is_link(v: Any) -> bool:
    return isinstance(v, list) and len(v) == 2 and isinstance(v[0], (str, int)) and isinstance(v[1], int)


def normalize_text(t: str | None) -> str:
    return re.sub(r"\s+", " ", (t or "")).strip()


HASH_VERSION = 2  # 1: positive only; 2: positive + negative


def text_key(d: dict | None) -> str:
    """Canonical text of one encoder node's input.

    Basic node: the text. SDXL node: g and l; when they are equal (or one is empty) it reads like
    the basic node, so the same words give the same key whichever encoder node was used."""
    if not d:
        return ""
    if "text" in d:
        return normalize_text(d["text"])
    g, l = normalize_text(d.get("g")), normalize_text(d.get("l"))
    if not l or g == l:
        return g
    if not g:
        return l
    return f"g: {g}\nl: {l}"


def prompt_hash(positive: dict, negative: dict | None = None) -> str:
    """Full sha256 hex of positive + negative prompt. Whitespace runs count as one space.
    Without a negative (or an empty one) the hash is the positive prompt's alone."""
    key = text_key(positive)
    neg = text_key(negative)
    if neg:
        key += "\nnegative: " + neg
    return hashlib.sha256(key.encode("utf-8")).hexdigest()


class Graph:
    def __init__(self, graph: dict):
        self.nodes = {str(k): v for k, v in graph.items() if isinstance(v, dict) and "class_type" in v}

    def node(self, nid) -> dict:
        n = self.nodes.get(str(nid))
        if n is None:
            raise ParseError(f"link to missing node {nid}")
        return n

    # ---------- generic value resolution
    def value(self, v: Any, depth: int = 0) -> Any:
        """Literal as is; a link is resolved to the upstream node's obvious value input."""
        if not _is_link(v) or depth > 20:
            return v
        n = self.node(v[0])
        inp = n.get("inputs", {})
        ct = n["class_type"]
        if ct == "StringConcatenate":
            a = self.value(inp.get("string_a"), depth + 1) or ""
            b = self.value(inp.get("string_b"), depth + 1) or ""
            d = self.value(inp.get("delimiter"), depth + 1) or ""
            return f"{a}{d}{b}"
        for k in ("value", "seed", "noise_seed", "int", "float", "number") + STRING_KEYS:
            if k in inp:
                return self.value(inp[k], depth + 1)
        # last resort: the only literal input
        lits = [x for x in inp.values() if not _is_link(x)]
        return lits[0] if len(lits) == 1 else None

    # ---------- the sampler
    def sampler(self) -> tuple[str, dict, list[str]]:
        warns = []
        ks = sorted((k for k, n in self.nodes.items() if n["class_type"] in SAMPLER_TYPES), key=lambda x: (len(x), x))
        if not ks:
            raise ParseError("no KSampler in the graph")
        if len(ks) > 1:
            warns.append(f"{len(ks)} samplers found, used node {ks[0]}")
        return ks[0], self.nodes[ks[0]], warns

    # ---------- model chain
    def model_chain(self, link: Any) -> tuple[str | None, list[dict]]:
        loras: list[dict] = []
        seen = set()
        cur = link
        while _is_link(cur):
            nid = str(cur[0])
            if nid in seen:
                break
            seen.add(nid)
            n = self.node(nid)
            inp = n.get("inputs", {})
            found = self._loras_at(inp)
            loras[0:0] = found  # upstream LoRAs first
            for key in ("ckpt_name", "unet_name", "model_name"):
                if isinstance(inp.get(key), str) and (key != "model_name" or "loader" in n["class_type"].lower()):
                    return inp[key], loras
            nxt = inp.get("model") if _is_link(inp.get("model")) else None
            if nxt is None:  # any other link that eventually reaches a loader
                for v in inp.values():
                    if _is_link(v):
                        m, l = self.model_chain(v)
                        if m:
                            return m, l + loras
                return None, loras
            cur = nxt
        return None, loras

    def _loras_at(self, inp: dict) -> list[dict]:
        out = []
        name = inp.get("lora_name")
        if isinstance(name, str):
            out.append({"name": name, "strength_model": inp.get("strength_model"), "strength_clip": inp.get("strength_clip")})
        for v in inp.values():  # stacked loaders: {"on": true, "lora": "...", "strength": 1}
            if isinstance(v, dict) and isinstance(v.get("lora"), str) and v.get("on", True) and v["lora"].lower() != "none":
                out.append({"name": v["lora"], "strength_model": v.get("strength"), "strength_clip": v.get("strengthTwo", v.get("strength"))})
        return out

    # ---------- prompts
    def text_for(self, link: Any, role: str) -> dict | None:
        """Follow conditioning back to its text encoder. Returns {"text":..} or {"g":..,"l":..}."""
        seen = set()
        cur = link
        while _is_link(cur):
            nid = str(cur[0])
            if nid in seen:
                return None
            seen.add(nid)
            n = self.node(nid)
            inp = n.get("inputs", {})
            if "text_g" in inp or "text_l" in inp:
                return {"g": self.value(inp.get("text_g")) or "", "l": self.value(inp.get("text_l")) or ""}
            if "text" in inp and ("clip" in inp or n["class_type"].startswith("CLIPTextEncode")):
                return {"text": self.value(inp["text"]) or ""}
            nxt = None
            for key in (role,) + CONDITIONING_FOLLOW:
                if _is_link(inp.get(key)):
                    nxt = inp[key]
                    break
            cur = nxt
        return None


def strip_ext(name: str | None) -> str | None:
    if not name:
        return name
    base = re.split(r"[\\/]", name)[-1]
    return re.sub(r"\.(safetensors|ckpt|pt|pth|bin|gguf|sft)$", "", base, flags=re.I)


def parse_graph(graph: dict) -> dict:
    """Flatten an API-format graph into the fields we index."""
    g = Graph(graph)
    sid, ks, warns = g.sampler()
    inp = ks["inputs"]
    model, loras = g.model_chain(inp.get("model"))
    pos = g.text_for(inp.get("positive"), "positive")
    neg = g.text_for(inp.get("negative"), "negative")
    if pos is None:
        raise ParseError("positive prompt not found")
    seed = g.value(inp.get("seed", inp.get("noise_seed")))
    cfg = g.value(inp.get("cfg"))
    steps = g.value(inp.get("steps"))
    if pos.get("text") is not None:
        positive = pos["text"]
    else:
        gg, ll = pos.get("g", ""), pos.get("l", "")
        positive = gg if (not ll or normalize_text(gg) == normalize_text(ll)) else f"g: {gg}\nl: {ll}"
    negative = None
    if neg is not None:
        negative = neg.get("text") if "text" in neg else (neg.get("g") or neg.get("l"))
    return {
        "sampler_node": sid,
        "model": strip_ext(model),
        "model_file": model,
        "loras": [dict(l, short=strip_ext(l["name"])) for l in loras],
        "seed": int(seed) if isinstance(seed, (int, float)) else None,
        "steps": int(steps) if isinstance(steps, (int, float)) else None,
        "cfg": float(cfg) if isinstance(cfg, (int, float)) else None,
        "sampler": g.value(inp.get("sampler_name")),
        "scheduler": g.value(inp.get("scheduler")),
        "denoise": g.value(inp.get("denoise")),
        "positive": positive,
        "positive_g": pos.get("g"),
        "positive_l": pos.get("l"),
        "negative": negative,
        "prompt_hash": prompt_hash(pos, neg),
        "warnings": warns,
    }
