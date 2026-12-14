"""How an image was made, read from its file: fixed, never set by people. Shown or hidden, never redefined."""
from __future__ import annotations

from dataclasses import replace

from .. import Attribute, Hooks, Module, Param, Show, sorting
from ..columns import listed, parse_spans, rows, searched
from ..columns import column as col
from . import _prompts
from ... import similar
from ...states import IMG

G = "generation"


def _model_label(al, v):
    return al.get(("model", v))


def _lora_where(attr, f):
    vals = f.picked.get(attr.key) or []
    if not vals:
        return None
    w, a = [], []
    for name in vals:
        if name == "(none)":
            w.append("(lora_names = '' OR lora_names IS NULL)")
        else:
            w.append("lora_names LIKE ?")
            a.append(f"%|{name}|%")
    join = " AND " if f.extra.get("lora_mode", "any") == "all" else " OR "  # several picked: images with any of them, or all of them
    return "(" + join.join(w) + ")", a


def _lora_values(attr, c, extra):
    """Counted per combination of LoRAs (counts.py): each LoRA's images, most recently used first."""
    from ... import db
    al, per = db.aliases(c), {}
    for r in rows(c, "lora_names"):
        for n in [x for x in r["v"].split("|") if x] or ["(none)"]:
            e = per.setdefault(n, [0, 0])
            e[0] += r["n"]
            e[1] = max(e[1], r["last"] or 0)
    return [{"value": k, "count": v[0], "label": "no LoRA" if k == "(none)" else al.get(("lora", k))} for k, v in sorted(per.items(), key=lambda x: -x[1][1])]


def _prompt_key(attr, f, desc):
    """A prompt sorts by its text (the positive prompt), in natural order. Its name is the collection's to sort by.
    The first 200 characters are compared (quick to compare); prompts that share them (one long preamble, then each
    its own scene) then sort by their hash, so each prompt's images stay together. char(1) sorts before any letter:
    a prompt that ends sooner still comes first."""
    return f"{sorting.text('substr(images.positive, 1, 200)')} || char(1) || coalesce(images.prompt_hash, '')"


def _strength_where(attr, f):
    """Images with a LoRA at one of these strengths (the model's): values and ranges, "0.2, 0-0.3"."""
    spans = parse_spans(f.extra.get("lstr", ""))
    if not spans:
        return None
    one = "json_extract(l.value, '$.strength_model') BETWEEN ? AND ?"
    return (f"EXISTS (SELECT 1 FROM json_each(coalesce(loras_json, '[]')) l WHERE {' OR '.join([one] * len(spans))})",
            [x for lo, hi in spans for x in (lo - 1e-9, hi + 1e-9)])


def _counted(col: str, value: str, when: str):
    from ...counts import Count
    return (Count(col, value, when, newest=True),)


SHOWN = f"I.missing = {IMG.PRESENT} AND I.has_meta = 1"
MODULE = Module("core_generation", "Generation", builtin=True, required=True, attributes=(
    Attribute("prompt", "Prompt", "prompt", G, required=True, show=Show(axis=True, card=True, sort=40),
              hooks=Hooks(where=_prompts.where, facet=_prompts.facet, values=_prompts.values, axis=lambda a: similar.axis(), key=_prompt_key,
                          counts=_counted("prompt", "I.prompt_hash", f"I.missing = {IMG.PRESENT}"))),
    Attribute("model", "Model", "text", G, show=Show(sidebar=50, panel=True, axis=True, card=True, sort=50), hooks=col("model", limit=6, label=_model_label)),
    Attribute("lora", "LoRA", "text", G, many=True, show=Show(sidebar=60, panel=True, axis=True, card=True, sort=60),
              hooks=Hooks(where=_lora_where, facet=listed(6), values=searched(_lora_values), axis=lambda a: "coalesce(lora_names, '')",
                          key=sorting.edge("FROM json_each(coalesce(loras_json, '[]')) l", "json_extract(l.value, '$.name')", False),
                          counts=_counted("lora_names", "I.lora_names", SHOWN), watch=("lora_names",),
                          params=(Param("lora_mode", "any", mode=True),))),
    Attribute("lora_strength", "LoRA strength", "text", G, many=True, show=Show(axis=True),
              hooks=Hooks(where=_strength_where, facet=lambda attr, c, picked, f: {"items": [], "total": 0}, axis=lambda a: "coalesce(loras_json, '')",
                          key=sorting.edge("FROM json_each(coalesce(loras_json, '[]')) l", "json_extract(l.value, '$.strength_model')", True),
                          params=(Param("lstr", check=parse_spans, narrows=True),))),
    Attribute("sampler", "Sampler", "text", G, show=Show(sidebar=70, panel=True, axis=True, card=True, sort=70, sort_group="Sampling"), hooks=col("sampler", limit=6)),
    Attribute("scheduler", "Scheduler", "text", G, show=Show(sidebar=80, panel=True, axis=True, card=True, sort=70, sort_group="Sampling"), hooks=col("scheduler", limit=6)),
    Attribute("steps", "Steps", "number", G, show=Show(sidebar=90, panel=True, axis=True, card=True, sort=70, sort_group="Sampling"), hooks=col("steps", int, order="value")),
    Attribute("cfg", "CFG", "number", G, show=Show(sidebar=100, panel=True, axis=True, card=True, sort=70, sort_group="Sampling"), hooks=col("cfg", float, order="value")),
    # sorted by only: its value is in the side panel's Sampling group
    Attribute("denoise", "Denoise", "number", G, show=Show(sort=70, sort_group="Sampling"), hooks=Hooks(key=lambda a, f, desc: "denoise")),
    Attribute("seed", "Seed", "number", G, show=Show(sidebar=110, panel=True, axis=True, card=True, sort=70, sort_group="Sampling"),
              hooks=col("seed", int, limit=6, order="n DESC, last DESC", ranges="seeds")),
    Attribute("dims", "Dimensions", "text", G, show=Show(panel=True, axis=True, sort=20),
              # the size the picture was generated at: an image a later pass enlarged is described as its original (made.py)
              hooks=replace(col("dims", limit=10, order="n DESC, last DESC", watch=("width", "height", "gen_w", "gen_h"),
                                value="CASE WHEN I.width IS NULL OR I.height IS NULL THEN NULL ELSE coalesce(I.gen_w, I.width) || 'x' || coalesce(I.gen_h, I.height) END"),
                            axis=lambda a: "coalesce(gen_w, width, 0) || 'x' || coalesce(gen_h, height, 0)",
                            key=lambda a, f, desc: "coalesce(gen_w, width) * coalesce(gen_h, height) * 65536 + coalesce(gen_w, width)")),  # by pixels, then width: each size together
))
