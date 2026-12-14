"""An image made in more than one job: generated, then enhanced (once or several times). Each job after the first
starts from the image before it, so the job that made the file says little about the picture: its seed, steps and
sampler are those of a light second pass.

Such an image is described by the workflow that makes it in one go: the generation it began as, with each later pass
fed by the picture before it instead of by a loaded file. That workflow regenerates the image from nothing, and it
still says what the picture is: the prompt, model, LoRAs, seed, steps and sampler of the generation. So an enhanced
image sits beside its original in the gallery, and differs from it only in what was done to it (the Enhanced
attribute).

Only for images that began as a generation from text. A picture that starts from a loaded image (img2img, an import)
has no such workflow, and is described by its own job as before.

The workflow travels in the file itself (the PNG's "comfyshelf" text, key "made"), beside the job ComfyUI ran, which
ComfyUI writes there on its own. A scan reads it back; nothing about it lives only in the database."""
from __future__ import annotations

import json
import re

from .graph import Graph, Out, is_link

KEY = "made"
_LOADS = re.compile(r"LoadImage|LoadVideo|VAEEncode", re.I)  # a picture brought in from outside the workflow
_SAVES = ("SaveImage", "PreviewImage")


def source(g: Graph) -> Out | None:
    """The picture a generation's workflow saves (what a later pass starts from); None when it saves none."""
    for n in g.nodes.values():
        if n.get("class_type") in _SAVES and is_link((n.get("inputs") or {}).get("images")):
            return Out.of(n["inputs"]["images"])
    return None


def from_text(graph: dict) -> bool:
    """Does this workflow make its picture from noise (its first sampler starts from an empty latent, not from a
    picture brought in), and save it? Pictures that only guide it (a ControlNet's, an adapter's) do not count: the
    picture itself still comes from the settings."""
    from .anatomy import SAMPLERS, Anatomy
    try:
        a = Anatomy(graph)
    except Exception:  # noqa: BLE001 - no sampler we know: not ours to describe
        return False
    node = a.nodes[a.sampler]
    start = (node.get("inputs") or {}).get("latent_image")
    if node["class_type"] not in SAMPLERS or not is_link(start):
        return False  # a detailer works on a picture it is given
    before = {str(start[0])} | a._behind(str(start[0]))
    return not any(_LOADS.search(str(a.nodes[k].get("class_type", ""))) for k in before if k in a.nodes) and source(a.g) is not None


def in_extra(made: dict | None) -> dict:
    """A job's extra data carrying the workflow its file is described by (jobqueue.add's extra)."""
    return {"extra_pnginfo": {"comfyshelf": {KEY: made}}} if made else {}


def of_extra(extra: str | dict | None) -> dict | None:
    """The workflow a job's file will be described by, from the job's extra data; None: its own."""
    try:
        ex = json.loads(extra) if isinstance(extra, str) else (extra or {})
        got = ((ex.get("extra_pnginfo") or {}).get("comfyshelf") or {}).get(KEY)
    except (ValueError, AttributeError):
        return None
    return got if isinstance(got, dict) and got else None


def of_text(comfyshelf_text: str | None) -> dict | None:
    """The same, from a file's "comfyshelf" text."""
    try:
        got = (json.loads(comfyshelf_text or "null") or {}).get(KEY)
    except (ValueError, AttributeError):
        return None
    return got if isinstance(got, dict) and got else None


def size(graph: dict) -> tuple[int, int] | None:
    """The size the picture was generated at (its empty latent's), which a later pass may have enlarged."""
    for n in graph.values():
        i = n.get("inputs", {}) if isinstance(n, dict) else {}
        if "Latent" in str(n.get("class_type", "")) and isinstance(i.get("width"), int) and isinstance(i.get("height"), int):
            return i["width"], i["height"]
    return None
