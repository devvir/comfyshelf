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


SIZE = "made_size"


def in_extra(made: dict | None, size: tuple[int, int] | None = None) -> dict:
    """A job's extra data carrying the workflow its file is described by (jobqueue.add's extra), and the size of the
    picture it began as (the original's own: a later pass may enlarge the file)."""
    return {"extra_pnginfo": {"comfyshelf": {KEY: made, **({SIZE: list(size)} if size and all(size) else {})}}} if made else {}


LIKE = "like"  # a job with no prompt of its own (a video recoloured, smoothed): its file is described as its source


def like_extra(source_graph: dict | None) -> dict:
    """A job's extra data saying its file is described by its source's workflow (the prompt, model and settings of
    what it was made from), while it keeps its own job and signature: a video recoloured stays among its prompt's."""
    return {"extra_pnginfo": {"comfyshelf": {LIKE: source_graph}}} if source_graph else {}


def read_like(comfyshelf_text: str | None) -> dict | None:
    """The workflow a file says describes it, when made by a job with no prompt of its own (like_extra)."""
    try:
        got = json.loads(comfyshelf_text or "null")
    except ValueError:
        return None
    like = got.get(LIKE) if isinstance(got, dict) else None
    return like if isinstance(like, dict) and like else None


def _read(ours) -> tuple[dict, tuple[int, int] | None] | None:
    if not isinstance(ours, dict) or not isinstance(ours.get(KEY), dict) or not ours[KEY]:
        return None
    s = ours.get(SIZE)
    ok = isinstance(s, list) and len(s) == 2 and all(isinstance(x, int) and x > 0 for x in s)
    return ours[KEY], (s[0], s[1]) if ok else size(ours[KEY])


def of_extra(extra: str | dict | None) -> dict | None:
    """The workflow a job's file will be described by, from the job's extra data; None: its own."""
    got = read_extra(extra)
    return got[0] if got else None


def read_extra(extra: str | dict | None) -> tuple[dict, tuple[int, int] | None] | None:
    """(the workflow, the size the picture began at), from a job's extra data; None: the job describes its file."""
    try:
        ex = json.loads(extra) if isinstance(extra, str) else (extra or {})
        return _read((ex.get("extra_pnginfo") or {}).get("comfyshelf"))
    except (ValueError, AttributeError):
        return None


def like_of(extra: str | dict | None) -> dict | None:
    """The workflow a job's file will be described by when the job has no prompt of its own (like_extra), from the
    job's extra data: its card in the gallery says the same while the job waits and runs."""
    try:
        ex = json.loads(extra) if isinstance(extra, str) else (extra or {})
        like = ((ex.get("extra_pnginfo") or {}).get("comfyshelf") or {}).get(LIKE)
    except (ValueError, AttributeError):
        return None
    return like if isinstance(like, dict) and like else None


def read_text(comfyshelf_text: str | None) -> tuple[dict, tuple[int, int] | None] | None:
    """The same, from a file's "comfyshelf" text."""
    try:
        return _read(json.loads(comfyshelf_text or "null"))
    except (ValueError, AttributeError):
        return None


def size(graph: dict) -> tuple[int, int] | None:
    """The size a workflow generates at (its empty latent's): what a file made before sizes were kept goes by."""
    for n in graph.values():
        i = n.get("inputs", {}) if isinstance(n, dict) else {}
        if "Latent" in str(n.get("class_type", "")) and isinstance(i.get("width"), int) and isinstance(i.get("height"), int):
            return i["width"], i["height"]
    return None
