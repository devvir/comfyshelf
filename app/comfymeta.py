"""Read ComfyUI generation metadata from PNG files.

ComfyUI's SaveImage writes two text chunks:
  "prompt"   - the executed graph in API format: {node_id: {"class_type": ..., "inputs": {...}}}
               where an input is either a literal value or a link [source_node_id, output_index]
  "workflow" - the editor's UI graph (positions, groups...). Not needed for parsing.

We walk the API graph backwards from the (single) sampler (see anatomy.py for its layouts):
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

from PIL import PngImagePlugin

from .graph import is_link

# big workflows can exceed Pillow's default 1 MB text-chunk limit
PngImagePlugin.MAX_TEXT_CHUNK = 64 * 1024 * 1024
PngImagePlugin.MAX_TEXT_MEMORY = 256 * 1024 * 1024

CONDITIONING_FOLLOW = ("conditioning", "conditioning_1", "conditioning_to", "conditioning_from", "cond")
STRING_KEYS = ("text", "value", "string", "prompt", "STRING", "text_a", "string_a")


class ParseError(Exception):
    pass


def read_png(path: str | Path) -> tuple[dict | None, str | None, int, int]:
    """Return (api_graph or None, raw workflow json or None, width, height), of a PNG or a video (media.py)."""
    from .media import info as carried
    info, w, h = carried(path)
    graph = None
    raw = info.get("prompt")
    if raw:
        try:
            graph = json.loads(raw)
        except (TypeError, ValueError):
            graph = None
    return graph, info.get("workflow"), w, h


_is_link = is_link


def normalize_text(t: str | None) -> str:
    return re.sub(r"\s+", " ", t).strip() if isinstance(t, str) else ""  # (a value that is no text, a switch's yes: no words)


HASH_VERSION = 3  # 1: positive only; 2: positive + negative; 3: every prompt of a workflow that has more than one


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


def prompt_hash(positive: dict, negative: dict | None = None, others: list[tuple[dict | None, dict | None]] = ()) -> str:
    """Full sha256 hex of positive + negative prompt. Whitespace runs count as one space.
    Without a negative (or an empty one) the hash is the positive prompt's alone. A workflow with more prompts (a
    second pass, a video's later parts): theirs follow, in order, so two jobs that differ in any of them differ."""
    def one(pos, neg):
        k, n = text_key(pos), text_key(neg)
        return k + ("\nnegative: " + n if n else "")
    key = one(positive, negative)
    for i, (pos, neg) in enumerate(others, 2):
        key += f"\nprompt {i}: " + one(pos, neg)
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
        if ct == "ComfySwitchNode":  # one of two values, by its switch (a template's Colourise): the one it sends on
            return self.value(inp.get("on_true" if self.value(inp.get("switch"), depth + 1) else "on_false"), depth + 1)
        for k in ("value", "seed", "noise_seed", "int", "float", "number") + STRING_KEYS:
            if k in inp:
                return self.value(inp[k], depth + 1)
        # last resort: the only literal input
        lits = [x for x in inp.values() if not _is_link(x)]
        return lits[0] if len(lits) == 1 else None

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
            if "prompt" in inp and "clip" in inp:  # an encoder taking the prompt with the image (Qwen Image, Mage, MiniMax): its second output is the negative
                key = "negative_prompt" if cur[1] == 1 and "negative_prompt" in inp else "prompt"
                return {"text": self.value(inp[key]) or ""}
            if n["class_type"] == "ConditioningZeroOut":  # an empty negative made from the positive (Z-Image, Flux)
                return {"text": ""}
            nxt = None
            for key in (role,) + CONDITIONING_FOLLOW:
                if _is_link(inp.get(key)):
                    nxt = inp[key]
                    break
            cur = nxt
        return None


def natural(s: str) -> list:
    """A sort key: case-insensitive, numbers as numbers (v2 before v10)."""
    return [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", s.casefold())]


def strip_ext(name: str | None) -> str | None:
    if not name:
        return name
    base = re.split(r"[\\/]", name)[-1]
    return re.sub(r"\.(safetensors|ckpt|pt|pth|bin|gguf|sft)$", "", base, flags=re.I)


def _words(t: dict | None) -> str | None:
    """A prompt's words as one text: SDXL's G and L when they differ, each named."""
    if t is None:
        return None
    if t.get("text") is not None:
        return t["text"]
    gg, ll = t.get("g", ""), t.get("l", "")
    return gg if (not ll or normalize_text(gg) == normalize_text(ll)) else f"g: {gg}\nl: {ll}"


def pictures_of(g: Graph, link) -> list[str]:
    """The picture files read into what a link carries, by name, in order: everything upstream of it."""
    from . import media
    found, seen, todo = [], set(), [link]
    while todo:
        nid = str(todo.pop(0)[0])
        n = g.nodes.get(nid)
        if nid in seen or n is None:
            continue
        seen.add(nid)
        inp = n.get("inputs") or {}
        if n.get("class_type") in media.IMAGE_IN and isinstance(inp.get("image"), str):
            found.append(inp["image"])
        todo += [v for v in inp.values() if _is_link(v)]
    return found


def parse_graph(graph: dict) -> dict:
    """Flatten an API-format graph into the fields we index (any sampler layout, see anatomy)."""
    from .anatomy import Anatomy
    a = Anatomy(graph)
    g = a.g
    model, loras = g.model_chain(a.model_link)
    pos = g.text_for(a.positive_link, "positive")
    neg = g.text_for(a.negative_link, "negative")
    shown = None  # the pictures that say what to make, where no words do
    if pos is None:
        # no words: what is made is said by a picture (a 3D model of what it shows). The job is described all the same,
        # with an empty prompt, and its files are grouped by that picture as others are by their words
        if not _is_link(a.positive_link):
            raise ParseError("positive prompt not found")
        shown = pictures_of(g, a.positive_link)
        pos = {"text": ""}
    num = lambda v, t: t(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None
    if pos.get("text") is not None:
        positive = pos["text"]
    else:
        gg, ll = pos.get("g", ""), pos.get("l", "")
        positive = gg if (not ll or normalize_text(gg) == normalize_text(ll)) else f"g: {gg}\nl: {ll}"
    negative = None
    if neg is not None:
        negative = neg.get("text") if "text" in neg else (neg.get("g") or neg.get("l"))
    return {
        "sampler_node": a.sampler,
        "family": a.family,
        "model": strip_ext(model),
        "model_file": model,
        "loras": [dict(l, short=strip_ext(l["name"])) for l in loras],
        "seed": num(a.value("seed"), int),
        "steps": num(a.value("steps"), int),
        "cfg": num(a.value("cfg"), float),
        "guidance": num(a.value("guidance"), float),
        "shift": num(a.value("shift"), float),
        "sampler": a.value("sampler"),
        "scheduler": a.value("scheduler"),
        "denoise": a.value("denoise"),
        "positive": positive,
        "positive_g": pos.get("g"),
        "positive_l": pos.get("l"),
        "negative": negative,
        "prompt_hash": hashlib.sha256(("picture: " + "\n".join(shown)).encode("utf-8")).hexdigest() if shown else
        prompt_hash(pos, neg, [(g.text_for(ps["positive_link"], "positive"), g.text_for(ps["negative_link"], "negative")) for ps in a.prompts[1:]]),
        "warnings": a.warnings,
        "passes": a.pass_info() if len(a.passes) > 1 else [],  # a schedule split in passes: each one's settings
        "prompts": [{"label": ps["label"], "positive": _words(g.text_for(ps["positive_link"], "positive")),
                     "negative": _words(g.text_for(ps["negative_link"], "negative"))}
                    for ps in a.prompts] if len(a.prompts) > 1 else [],  # more than one prompt: each, by name
    }
