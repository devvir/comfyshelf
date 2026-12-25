"""Extend a video with any workflow that makes a video from a picture. The picture becomes the last frame of the video,
and what the workflow saves goes after it: brought to the video's size, frame rate and colours, its sound after the
video's (engine/comfyshelf_video, ShelfExtendVideo). The workflow itself is not touched: only what it loads and what it
saves change, both outside the box its settings are on. So every image-to-video template, and every one the user
saved, extends too, with the settings it has.

Such a template is named after the one it comes from: "extend:<its path>" (templates.file's, or saved:<...>)."""
from __future__ import annotations

import copy
import json
from pathlib import Path

from . import media

PREFIX = "extend:"
TIPS = {"Prompt": "What happens in the new part. It starts as the video's latest prompt.",
        "colour strength": "How closely the new part's colours follow the colours the video ends on. 1 takes the jump at the seam out fully, and 0 leaves the new part as it was made.",
        "megapixels": "The size the new part is made at, in millions of pixels. It starts at the size the model is made for, or the video's own when that is smaller. A larger part takes much longer. The part is brought to the video's size either way."}
SMOOTH = "film_net_fp16.safetensors"  # frames in between, for a part made at another frame rate than the video's
SMOOTH_URL = "https://huggingface.co/Comfy-Org/frame_interpolation/resolve/main/frame_interpolation/film_net_fp16.safetensors"


class NotThis(ValueError):
    """The workflow cannot extend a video: it does not make one video from one picture."""


def _loader(wf: dict) -> dict:
    found = [n for n in wf["nodes"] if n["type"] == "LoadImage" and any(o.get("links") for o in n.get("outputs") or [])]
    if len(found) != 1:
        raise NotThis("This workflow does not start from one picture.")
    return found[0]


def _saver(wf: dict) -> dict:
    found = [n for n in wf["nodes"] if n["type"] == "SaveVideo" and any(i["name"] == "video" and i.get("link") is not None for i in n.get("inputs") or [])]
    if len(found) != 1:
        raise NotThis("This workflow does not save one video.")
    return found[0]


class _Top:
    """The nodes and links outside the box, added to."""

    def __init__(self, wf: dict):
        self.wf = wf
        self.id = max([n["id"] for n in wf["nodes"]] + [int(wf.get("last_node_id") or 0)])
        self.link = max([l[0] for l in wf["links"]] + [int(wf.get("last_link_id") or 0)] + [0])

    def add(self, type_: str, title: str, pos: tuple[int, int], inputs: list[tuple[str, str]], outputs: list[tuple[str, str]], values: list) -> dict:
        self.id += 1
        n = {"id": self.id, "type": type_, "pos": list(pos), "size": [300, 120], "flags": {}, "order": 0, "mode": 0, "title": title,
             "inputs": [{"name": k, "type": t, "link": None} for k, t in inputs], "properties": {"Node name for S&R": type_},
             "outputs": [{"name": k, "type": t, "links": [], "slot_index": i} for i, (k, t) in enumerate(outputs)], "widgets_values": values}
        self.wf["nodes"].append(n)
        return n

    def wire(self, a: dict, slot: int, b: dict, name: str) -> None:
        to = next(i for i, x in enumerate(b["inputs"]) if x["name"] == name)
        old = b["inputs"][to].get("link")
        if old is not None:
            self.cut(old)
        self.link += 1
        self.wf["links"].append([self.link, a["id"], slot, b["id"], to, a["outputs"][slot]["type"]])
        a["outputs"][slot]["links"] = [*(a["outputs"][slot].get("links") or []), self.link]
        b["inputs"][to]["link"] = self.link

    def cut(self, link: int) -> None:
        self.wf["links"] = [l for l in self.wf["links"] if l[0] != link]
        for n in self.wf["nodes"]:
            for o in n.get("outputs") or []:
                if link in (o.get("links") or []):
                    o["links"] = [x for x in o["links"] if x != link]

    def done(self) -> None:
        self.wf["last_node_id"], self.wf["last_link_id"] = self.id, self.link


def fits(wf: dict) -> bool:
    """Whether a workflow can extend a video: one picture in, one video saved, its settings on one box."""
    try:
        _loader(wf), _saver(wf)
    except NotThis:
        return False
    return box(wf) is not None


def box(wf: dict) -> tuple[dict, dict] | None:
    """The box the settings are on, and its definition."""
    subs = {s["id"]: s for s in (wf.get("definitions") or {}).get("subgraphs") or []}
    n = next((n for n in wf["nodes"] if n["type"] in subs), None)
    return (n, subs[n["type"]]) if n else None


def of(wf: dict, title: str = "") -> dict:
    """The workflow, extending a video in place of starting one from a picture. NotThis: it cannot."""
    wf = copy.deepcopy(wf)
    picture, saver, top = _loader(wf), _saver(wf), _Top(wf)
    x, y = picture["pos"][0], picture["pos"][1]
    video = top.add("LoadVideo", "Video", (x - 720, y), [], [("VIDEO", "VIDEO")], ["example.mp4", "image"])
    end = top.add("Video Slice", "The video's last second", (x - 380, y), [("video", "VIDEO")], [("VIDEO", "VIDEO")], [-1.0, 0.0, False])
    parts = top.add("GetVideoComponents", "Its frames", (x - 380, y + 200), [("video", "VIDEO")],
                    [("images", "IMAGE"), ("audio", "AUDIO"), ("fps", "FLOAT")], [])
    last = top.add("ImageFromBatch", "Last frame", (x, y), [("image", "IMAGE")], [("IMAGE", "IMAGE")], [-1, 1])
    top.wire(video, 0, end, "video")
    top.wire(end, 0, parts, "video")
    top.wire(parts, 0, last, "image")
    for o in picture["outputs"]:  # what read the picture reads the last frame (nothing reads its mask: converting.usable)
        for link in [l for l in wf["links"] if l[0] in (o.get("links") or [])]:
            to = next(n for n in wf["nodes"] if n["id"] == link[3])
            top.wire(last, 0, to, to["inputs"][link[4]]["name"])
    link = next(l for l in wf["links"] if l[0] == next(i for i in saver["inputs"] if i["name"] == "video")["link"])
    made = next(n for n in wf["nodes"] if n["id"] == link[1])
    join = top.add("ShelfExtendVideo", "The video and the next part", tuple(saver["pos"]), [("video", "VIDEO"), ("part", "VIDEO"), ("last_frame", "IMAGE")],
                   [("VIDEO", "VIDEO")], [1.0])
    saver["pos"] = [saver["pos"][0] + 380, saver["pos"][1]]
    top.wire(video, 0, join, "video")
    top.wire(made, link[2], join, "part")
    top.wire(last, 0, join, "last_frame")
    top.wire(join, 0, saver, "video")
    wf["nodes"].remove(picture)
    top.done()
    shelf = (wf.setdefault("extra", {})).setdefault("shelf", {})
    for k in ("usual", "length", "choose_parts"):  # what it is among the workflows that start from a picture
        shelf.pop(k, None)
    name = title or shelf.get("title") or "A saved workflow"
    shelf.update(title=f"Extend a video: {name}", menu=f"Extend: {name}", applies_to="videos", keeps_source=True, extends=True,
                 tips={**(shelf.get("tips") or {}), **TIPS})
    return wf


def _setting(wf: dict, name: str) -> tuple[list, int] | None:
    """Where a setting of the box keeps its value: (the box's values, the place in them)."""
    found = box(wf)
    names = [i["name"] for i in found[0]["inputs"] if i.get("widget")] if found else []
    return (found[0]["widgets_values"], names.index(name)) if name in names and len(found[0].get("widgets_values") or []) > names.index(name) else None


def rate_of(wf: dict) -> float | None:
    """The frame rate the part is made at: the box's own setting, else what the workflow creates its video with."""
    at = _setting(wf, "Frames per second")
    if at:
        return float(at[0][at[1]])
    for n in [*(m for s in (wf.get("definitions") or {}).get("subgraphs") or [] for m in s["nodes"]), *wf["nodes"]]:
        v = n.get("widgets_values")
        if n["type"] == "CreateVideo" and isinstance(v, list) and v and isinstance(v[0], (int, float)):
            return float(v[0])
    return None


def times(made: float, shown: float) -> int:
    """How many times its frames a part made at one rate needs, to be shown at another with even motion: 1 when the
    rates are the same or go into each other, else the fewest that do (24 for 16: 2, every third frame), 4 at most."""
    if made <= 0 or shown <= 0 or abs(made - shown) / shown < 0.02:
        return 1
    return next((k for k in (1, 2, 3) if abs(made * k / shown - round(made * k / shown)) < 0.02 and made * k >= shown), 4)


def for_video(wf: dict, path: Path | None) -> dict:
    """The workflow for this video: the part made at the size the template has (what its model is made for: twice the
    pixels is about four times the work), or the video's when that is smaller, and at its frame rate where the model
    takes one. A part made at another rate gets frames in between, so its motion stays even at the video's."""
    if path is None or not path.exists():
        return wf
    wf = copy.deepcopy(wf)
    shown, _ = media.timing(path)
    try:
        with media.picture(path, 0) as im:
            w, h = im.size
    except OSError:
        w = h = 0
    at = _setting(wf, "megapixels")
    if at and w and h:
        at[0][at[1]] = min(at[0][at[1]], round(w * h / 1024 / 1024, 4))
    at = _setting(wf, "Frames per second")
    if at and shown and 20 <= shown <= 50:
        at[0][at[1]] = round(shown)
    made = rate_of(wf)
    k = times(made, shown) if made and shown else 1
    if k > 1:
        _smooth(wf, made, k)
    return wf


def _smooth(wf: dict, made: float, k: int) -> None:
    """k times the part's frames (FILM), between the box and the join."""
    top = _Top(wf)
    join = next(n for n in wf["nodes"] if n["type"] == "ShelfExtendVideo")
    link = next(l for l in wf["links"] if l[0] == next(i for i in join["inputs"] if i["name"] == "part")["link"])
    box_ = next(n for n in wf["nodes"] if n["id"] == link[1])
    x, y = join["pos"][0], join["pos"][1] + 260
    model = top.add("FrameInterpolationModelLoader", "Smoother motion model", (x, y), [], [("INTERP_MODEL", "INTERP_MODEL")], [SMOOTH])
    model["properties"]["models"] = [{"name": SMOOTH, "url": SMOOTH_URL, "directory": "frame_interpolation"}]
    took = top.add("GetVideoComponents", "The part's frames", (x, y + 140), [("video", "VIDEO")], [("images", "IMAGE"), ("audio", "AUDIO"), ("fps", "FLOAT")], [])
    more = top.add("FrameInterpolate", "Frames in between", (x + 340, y), [("interp_model", "INTERP_MODEL"), ("images", "IMAGE")], [("IMAGE", "IMAGE")], [k])
    back = top.add("CreateVideo", "The part, at more frames a second", (x + 340, y + 160), [("images", "IMAGE"), ("audio", "AUDIO")], [("VIDEO", "VIDEO")], [made * k, "auto", "sRGB", "auto", "none"])
    top.wire(box_, link[2], took, "video")
    top.wire(model, 0, more, "interp_model")
    top.wire(took, 0, more, "images")
    top.wire(more, 0, back, "images")
    top.wire(took, 1, back, "audio")
    top.wire(back, 0, join, "part")
    top.done()


def packed(wf: dict, defs, name: str) -> dict:
    """A saved workflow with its settings on one box, as our templates have them: one made without a box gets one."""
    if not isinstance(wf.get("nodes"), list):
        raise NotThis("This workflow was saved without its canvas. Open it on the canvas and save it again.")
    if box(wf):
        return wf
    from tools import subgraphs
    return subgraphs.pack(copy.deepcopy(wf), defs, name, name, {})


def offered(c) -> list[dict]:
    """Our templates (and yours in the templates folders) that extend a video this way: {path, title, family, usual}, each
    family's usual one first. Not those of a length of their own choosing (made in parts: a video is extended again
    instead), nor those whose picture only guides them and is not the first frame (guides), nor one a template of the Extend menu does better (its shelf's instead_of)."""
    from . import converting, templates
    instead, out = set(), []
    for g in templates.index():
        for t in g["templates"]:
            if t.get("keeps_source"):
                instead.add((_shelf(t["path"]) or {}).get("instead_of"))
    for t in converting.of_kind("i2v", c):
        wf = _read(t["path"])
        shelf = ((wf or {}).get("extra") or {}).get("shelf") or {}
        if wf and Path(t["path"]).stem not in instead and not shelf.get("choose_parts") and not shelf.get("guides") and fits(wf):
            out.append(t)
    return out


def _read(path: str) -> dict | None:
    from . import templates
    f = templates.file(path)
    try:
        return json.loads(f.read_text()) if f else None
    except (OSError, ValueError):
        return None


def _shelf(path: str) -> dict | None:
    return ((_read(path) or {}).get("extra") or {}).get("shelf")


def template(path: str, defs) -> dict:
    """The workflow named "extend:<path>". NotThis: it is not there, or cannot extend."""
    name = path.removeprefix(PREFIX)
    from . import saved
    if name.startswith(saved.SAVED):
        try:
            return of(packed(saved.read(name), defs, saved.title(name)), saved.title(name))
        except ValueError as e:
            raise NotThis(str(e)) from None
    wf = _read(name)
    if wf is None:
        raise NotThis("That template no longer exists.")
    return of(wf)
