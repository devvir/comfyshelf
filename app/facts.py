"""What was chosen for a file or a job, beyond the model, sampling and prompt the library indexes: its kind and
workflow, its text encoders, VAEs and other files, how a video was made (length, parts, sound), and the settings its
workflow offered. Read from the job alone, whatever made it: New task, a menu's template or the canvas. The side
panel shows them (features/detail/facts.ts), in the groups named here.

Nothing here is about one template: a setting a workflow offers is one its box shows (canvas.to_api notes them in the
job: _meta.set), or a value node with a name of its own."""
from __future__ import annotations

import re

from . import converting, media
from .anatomy import ENCODER_LOADERS, MODEL_KEYS, VAE_LOADERS, Anatomy, Slot
from .comfymeta import ParseError, _is_link, strip_ext

MODEL, SAMPLING, VIDEO, SETTINGS, APPLIED = "model", "sampling", "video", "settings", "applied"
_FILE = re.compile("(" + "|".join(re.escape(x) for x in media.MODEL_EXT) + ")$", re.I)
# what another file a job loads is for, by the node that loads it (the first that matches); else its node's title
_USES = [(re.compile(p, re.I), label) for p, label in (
    (r"clip_?vision", "CLIP vision"), (r"control_?net", "ControlNet"), (r"ip_?adapter", "IP-Adapter"), (r"interpolat|rife|film", "frame interpolation"),
    (r"upscale", "upscaler"), (r"audio", "audio encoder"), (r"patch", "model patch"))]
_PLAIN = re.compile(r"^(primitive\w*|int|float|string|boolean|value|string \(multiline\))$", re.I)  # a value node nobody named
# shown by the panel's own rows, by the input they set or the name they have
_TOLD = {"text", "prompt", "seed", "noise_seed", "steps", "cfg", "sampler_name", "scheduler", "denoise", "guidance", "shift", "lora_name", "strength_model",
         "strength_clip", "filename_prefix"}
_TOLD_NAMES = re.compile(r"^(prompt|negative( prompt)?|seconds|seed|system prompt)\b", re.I)
_SHOWN = {"megapixels": "megapixels"}  # inputs worth a row in any workflow, box or not


def of(graph: dict | None) -> list[dict]:
    """The rows: {group, label, value}. None that repeats what the side panel says elsewhere."""
    nodes = {str(k): n for k, n in (graph or {}).items() if isinstance(n, dict) and n.get("class_type") and isinstance(n.get("inputs"), dict)}
    if not nodes:
        return []
    try:
        a = Anatomy(nodes)
    except (ParseError, KeyError, TypeError, ValueError):  # a job without a sampler: its files and settings still show
        a = None
    out = [*_model(nodes, a), *_schedule(nodes, a)]
    if converting.kind_of(nodes).endswith("v"):
        out += _video(nodes, a)
    return out + settings(nodes, a)


def applied(graph: dict | None) -> list[dict]:
    """The rows of what was done to a file that is described as its source (made slower, upscaled): what did it, the
    files it used and its settings."""
    rows = [r for r in of(graph) if r["group"] in (MODEL, SETTINGS) and r["label"] != "kind"]
    return [r | {"group": APPLIED} for r in rows]


def _row(group: str, label: str, value) -> dict:
    return {"group": group, "label": label if label[1:2].isupper() else label[:1].lower() + label[1:], "value": value}


def _title(n: dict) -> str:
    return str((n.get("_meta") or {}).get("title") or n["class_type"])


def _ordered(nodes: dict) -> list[tuple[str, dict]]:
    return sorted(nodes.items(), key=lambda x: [int(p) if p.isdigit() else 0 for p in x[0].split(":")])


def workflow_name(nodes: dict) -> str | None:
    """The box a job ran in: its template's name, or the name the user gave it."""
    return next((v for _, n in _ordered(nodes) if isinstance(v := (n.get("_meta") or {}).get("in"), str) and v), None)


def _model(nodes: dict, a: Anatomy | None) -> list[dict]:
    out = [_row(MODEL, "kind", converting.KINDS.get(converting.kind_of(nodes), ""))]
    if name := workflow_name(nodes):
        out.append(_row(MODEL, "workflow", name))
    main = {a.model_file} | {p["model"] for p in a.pass_info()} if a else set()
    found: dict[str, list[str]] = {}
    for _, n in _ordered(nodes):
        kind = n["class_type"]
        for key, v in n["inputs"].items():
            if not isinstance(v, str) or not _FILE.search(v) or key == "lora_name" or v in main or kind.startswith("Load"):
                continue
            if kind in ENCODER_LOADERS:
                label = "text encoder"
            elif kind in VAE_LOADERS or "vae" in kind.lower():
                label = "audio VAE" if "audio" in f"{_title(n)} {v}".lower() else "VAE"
            elif key in MODEL_KEYS:
                label = "other model"
            else:
                label = next((name for p, name in _USES if p.search(kind)), None) or _title(n)
            if strip_ext(v) not in found.setdefault(label, []):
                found[label].append(strip_ext(v))
    return out + [_row(MODEL, label, "\n".join(files)) for label, files in found.items() if files]


def _schedule(nodes: dict, a: Anatomy | None) -> list[dict]:
    """The steps of a schedule written out noise level by noise level (LTX): how many each run takes."""
    if a and a.value("steps") is not None:
        return []
    runs = [len(re.findall(r"[\d.]+", v)) - 1 for _, n in _ordered(nodes) if n["class_type"] == "ManualSigmas" and isinstance(v := n["inputs"].get("sigmas"), str)]
    runs = [r for r in runs if r > 0]
    if not runs:
        return []
    if len(set(runs)) == 1:
        return [_row(SAMPLING, "steps", str(runs[0]))]
    return [_row(SAMPLING, "steps", ", then ".join(str(r) for r in dict.fromkeys(runs)))]


def _video(nodes: dict, a: Anatomy | None) -> list[dict]:
    out = []
    asked = None
    if a and "seconds" in a.slots:
        asked = a.value("seconds")
    elif a and a.length:
        asked = a.length.seconds(a.value_of(a.length.slot))
    if isinstance(asked, (int, float)) and not isinstance(asked, bool):
        out.append(_row(VIDEO, "length chosen", f"{asked:g} s"))
    parts = sum("length" in n["inputs"] and ({"width", "height"} <= n["inputs"].keys() or "Continue" in k) for n in nodes.values() if (k := n["class_type"]))
    if parts > 1 or (parts and not any("LoadVideo" in n["class_type"] for n in nodes.values())):  # (a video changed: its parts, when it took several)
        out.append(_row(VIDEO, "made", f"in {parts} parts" if parts > 1 else "in one go"))
    makes = next((n for n in nodes.values() if n["class_type"] in ("CreateVideo", "VHS_VideoCombine")), None)
    if makes:
        out.append(_row(VIDEO, "sound", _sound(nodes, makes["inputs"].get("audio"))))
    return out


def _sound(nodes: dict, link) -> str:
    """Where a video's sound is from: the nodes behind it, the nearest that says."""
    todo, seen = [link], set()
    while todo:
        v = todo.pop(0)
        if not _is_link(v) or str(v[0]) in seen:
            continue
        seen.add(str(v[0]))
        n = nodes.get(str(v[0]))
        if not n:
            continue
        kind = n["class_type"]
        if "LoadAudio" in kind:
            return str(n["inputs"].get("audio") or "from a file")
        if "LoadVideo" in kind or "GetVideoComponents" in kind:
            return "the source video's"
        if "DecodeAudio" in kind or "AudioVAEDecode" in kind:
            return "made with the video"
        todo += n["inputs"].values()
    return "yes" if seen else "none"


def settings(nodes: dict, a: Anatomy | None = None) -> list[dict]:
    """The settings the job's workflow offered, by the names it gave them, with their values in this job."""
    told = {(s.node, s.key) for s in a.slots.values()} if a else set()
    told |= {(s.node, s.key) for g in a.groups.values() for s in g} if a else set()
    if a and a.length:
        told.add((a.length.slot.node, a.length.slot.key))
    if a:
        for ps in a.prompts:
            told |= {(s.node, s.key) for role in ("positive", "negative") for s in (ps[role] or {}).values() if isinstance(s, Slot)}
    out, seen = [], set()
    for nid, n in _ordered(nodes):
        meta, title = n.get("_meta") or {}, _title(n)
        offered = meta.get("set") if isinstance(meta.get("set"), dict) else {}
        named = "value" if n["class_type"].startswith("Primitive") and not _PLAIN.match(title) else None
        for key, v in n["inputs"].items():
            label = offered.get(key) or (title if key == named else None) or _SHOWN.get(key)
            if not label or (key in _SHOWN and v == 0) or (isinstance(v, str) and v.startswith(("[", "{"))) or _is_link(v) or isinstance(v, (dict, list)) or v is None or v == "":
                continue
            if isinstance(v, str) and len(v) > 200 and key not in offered:  # words the workflow is built on, not chosen
                continue
            if (nid, key) in told or key in _TOLD or _TOLD_NAMES.match(label) or (isinstance(v, str) and _FILE.search(v)):
                continue
            said = ("On" if v else "Off") if isinstance(v, bool) else f"{v:.10g}" if isinstance(v, float) else str(v)
            if (label, said) not in seen:
                seen.add((label, said))
                out.append(_row(SETTINGS, label, said))
    return out
