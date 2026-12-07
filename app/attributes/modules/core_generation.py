"""How an image was made, read from its file: fixed, never set by people. Shown or hidden, never redefined."""
from __future__ import annotations

from .. import Attribute, Hooks, Module, Show
from ..columns import listed, rows, searched
from ..columns import column as col
from . import _prompts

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
    return " AND ".join(w), a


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


def _counted(col: str, value: str, when: str):
    from ...counts import Count
    return (Count(col, value, when, newest=True),)


SHOWN = "I.missing = 0 AND I.has_meta = 1"
MODULE = Module("core_generation", "Generation", builtin=True, required=True, attributes=(
    Attribute("prompt", "Prompt", "prompt", G, required=True, show=Show(axis=True),
              hooks=Hooks(where=_prompts.where, facet=_prompts.facet, values=_prompts.values, axis=lambda a: "prompt_hash",
                          counts=_counted("prompt", "I.prompt_hash", "I.missing = 0"))),
    Attribute("model", "Model", "text", G, show=Show(sidebar=50, panel=True, axis=True), hooks=col("model", limit=6, label=_model_label)),
    Attribute("lora", "LoRA", "text", G, many=True, show=Show(sidebar=60, panel=True, axis=True),
              hooks=Hooks(where=_lora_where, facet=listed(6), values=searched(_lora_values), axis=lambda a: "coalesce(lora_names, '')",
                          counts=_counted("lora_names", "I.lora_names", SHOWN), watch=("lora_names",))),
    Attribute("lora_strength", "LoRA strength", "text", G, many=True, show=Show(axis=True), hooks=Hooks(axis=lambda a: "coalesce(loras_json, '')")),
    Attribute("sampler", "Sampler", "text", G, show=Show(sidebar=70, panel=True, axis=True), hooks=col("sampler", limit=6)),
    Attribute("scheduler", "Scheduler", "text", G, show=Show(sidebar=80, panel=True, axis=True), hooks=col("scheduler", limit=6)),
    Attribute("steps", "Steps", "number", G, show=Show(sidebar=90, panel=True, axis=True), hooks=col("steps", int, order="value")),
    Attribute("cfg", "CFG", "number", G, show=Show(sidebar=100, panel=True, axis=True), hooks=col("cfg", float, order="value")),
    Attribute("seed", "Seed", "number", G, show=Show(sidebar=110, panel=True, axis=True),
              hooks=col("seed", int, limit=6, order="n DESC, last DESC", ranges="seeds")),
    Attribute("dims", "Dimensions", "text", G, show=Show(panel=True, axis=True),
              hooks=Hooks(axis=lambda a: "coalesce(width, 0) || 'x' || coalesce(height, 0)")),
))
