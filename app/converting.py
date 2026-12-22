"""Convert to video: a picture's menu offers templates that make a video from one picture (its submenu's entries
are each user's: prefs convert.menu.entries). A template is one when it takes a single picture and saves a video,
ours or one of yours; it is found by its nodes, with no word of New task in it. New task opens with the template
(generate.choose, workflow "template:<path>"), each picture in its picture input."""
from __future__ import annotations

import json

from . import templates

TEMPLATE = "template:"  # New task's workflow name for a template: "template:<path>" (templates.file), or
PARTS = "?parts="       # "template:<path>?parts=N" for one made in as many parts as chosen (its shelf's choose_parts)
IMAGE_IN = {"LoadImage"}
VIDEO_OUT = {"SaveVideo", "SaveWEBM", "SaveAnimatedWEBP", "SaveAnimatedPNG", "VHS_VideoCombine"}
VIDEO_IN = {"LoadVideo", "VHS_LoadVideo", "VHS_LoadVideoPath"}


def _types(wf: dict) -> list[str]:
    """Every node's type, of a workflow file (with its subgraphs) or a job (API format)."""
    if isinstance(wf.get("nodes"), list):
        subs = ((wf.get("definitions") or {}).get("subgraphs") or [])
        return [n.get("type", "") for n in wf["nodes"]] + [n.get("type", "") for s in subs for n in s.get("nodes") or []]
    return [n.get("class_type", "") for n in wf.values() if isinstance(n, dict)]


def makes_video_from_a_picture(wf: dict) -> bool:
    """One picture in, a video out, no video in."""
    types = _types(wf)
    return sum(t in IMAGE_IN for t in types) == 1 and any(t in VIDEO_OUT for t in types) and not any(t in VIDEO_IN for t in types)


def candidates() -> list[dict]:
    """Every template, ours and yours, that makes a video from one picture: {path, title, description}. Read from
    the files each time (the Convert to video page, as it opens)."""
    out = []
    for g in templates.index():
        for t in g["templates"]:
            f = templates.file(t["path"])
            try:
                wf = json.loads(f.read_text()) if f else None
            except (OSError, ValueError):
                continue
            if isinstance(wf, dict) and makes_video_from_a_picture(wf):
                about = " ".join(x for x in (t.get("purpose"), t.get("description")) if x)
                out.append({"path": t["path"], "title": t["title"], "description": about, "group": g["title"]})
    return out


def split(rest: str) -> tuple[str, int | None]:
    """A template's name after "template:": (its path, the parts chosen or None)."""
    path, _, n = rest.partition(PARTS)
    return path, int(n) if n.isdigit() else None


def parts_of(wf: dict, chosen: int | None) -> dict | None:
    """A template made in parts the user chooses (its shelf's choose_parts): {value, min, max, first, step, fps},
    the value the chosen one kept within its limits, else the template's own. None: not one."""
    meta = (wf.get("extra") or {}).get("shelf") or {}
    ch = meta.get("choose_parts")
    if not isinstance(ch, dict) or not meta.get("spec"):
        return None
    value = max(ch["min"], min(ch["max"], chosen or ch["default"]))
    return {**ch, "value": value}


def workflow(rest: str, defs) -> tuple[dict, dict | None]:
    """A template's workflow as New task uses it: built again in the parts chosen, when it is one made in parts the
    user chooses (its own spec, a few milliseconds). (workflow, parts as parts_of says)."""
    path, chosen = split(rest)
    wf = read(path)
    parts = parts_of(wf, chosen)
    if parts and parts["value"] != parts["default"]:
        from tools import templates as builder  # the shipped template's own spec (its shelf names it)
        wf = builder.build(wf["extra"]["shelf"]["spec"], defs, parts=parts["value"])[1]
    return wf, parts


def read(path: str) -> dict:
    """A template's workflow file, for New task. ValueError: not one, or not one that makes a video from a picture."""
    f = templates.file(path)
    if f is None:
        raise ValueError("That template no longer exists.")
    wf = json.loads(f.read_text())
    if not makes_video_from_a_picture(wf):
        raise ValueError("That template does not make a video from a picture.")
    return wf
