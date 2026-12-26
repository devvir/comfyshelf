"""A part of a picture, as a picture of its own: what a model is given when only that part matters (one person of
several). The picture it is cut from is never changed. A cut is a file in the data folder's cuts/, named by what it is
of, so it is made once; it is made again whenever it is asked for and gone."""
from __future__ import annotations

import io
import json
import time
from pathlib import Path

from . import media

Box = tuple[float, float, float, float]  # left, top, width, height, each as a share of the picture
LEAST = 0.02       # of a side
KEPT_S = 30 * 86400


def box_of(value) -> Box | None:
    """A box as it is kept: inside the picture, to a ten-thousandth. None: the whole picture."""
    if not value:
        return None
    x, y, w, h = (float(v) for v in value)
    x, y = min(max(x, 0), 1 - LEAST), min(max(y, 0), 1 - LEAST)
    w, h = min(max(w, LEAST), 1 - x), min(max(h, LEAST), 1 - y)
    box = tuple(round(v, 4) for v in (x, y, w, h))
    return None if box == (0, 0, 1, 1) else box  # type: ignore[return-value]


def _part(path: str | Path, box: Box):
    from PIL import ImageOps
    with media.opened(path) as im:
        im = ImageOps.exif_transpose(im)  # as it is seen
        (W, H), (x, y, w, h) = im.size, box
        left, top = min(int(x * W), W - 1), min(int(y * H), H - 1)
        part = im.crop((left, top, max(left + 1, min(W, round((x + w) * W))), max(top + 1, min(H, round((y + h) * H)))))
        return part.convert("RGBA" if "A" in part.getbands() or "transparency" in im.info else "RGB")


def cut(data_dir: Path, path: str, sha256: str, box: Box) -> Path:
    """The part, as a file."""
    to = data_dir / "cuts" / f"{sha256[:16]}-{'-'.join(str(round(v * 10000)) for v in box)}.png"
    if to.is_file():
        to.touch()
        return to
    to.parent.mkdir(parents=True, exist_ok=True)
    tmp = to.with_suffix(".tmp")
    _part(path, box).save(tmp, "PNG")
    tmp.replace(to)
    return to


def preview(path: str, box: Box, size: int = 384) -> bytes:
    """The part, small, as a WebP."""
    im = _part(path, box)
    im.thumbnail((size, size))
    out = io.BytesIO()
    im.save(out, "WEBP", quality=85)
    return out.getvalue()


def sweep(c, data_dir: Path) -> None:
    """The cuts nothing asked for in a month, gone, except those a job in the queue is still to be given."""
    old = [f for f in (data_dir / "cuts").glob("*.*") if time.time() - f.stat().st_mtime > KEPT_S]
    if not old:
        return
    from .states import JOB
    wanted = {p for (inputs,) in c.execute("SELECT inputs FROM queue WHERE state IN (?, ?) AND inputs LIKE '%/cuts/%'", (JOB.WAITING, JOB.RUNNING)) for p, _ in json.loads(inputs)}
    for f in old:
        if str(f) not in wanted:
            f.unlink(missing_ok=True)


REMOVER = "birefnet.safetensors"


def alone(job: dict, loaders: list[str]) -> dict:
    """A job with whoever is in these pictures (their loaders) cut out of them, on plain grey: for a template that has no such
    step of its own, as a changed copy of ours (tools/template_specs/_parts.py: cut_out draws the same)."""
    out = {k: {**n, "inputs": dict(n["inputs"])} for k, n in job.items()}
    if loaders:
        out["cut"] = {"class_type": "LoadBackgroundRemovalModel", "inputs": {"bg_removal_name": REMOVER}, "_meta": {"title": "Background removal"}}
    for at in loaders:
        whole = [at, 0]
        for n in out.values():
            n["inputs"] = {k: [f"cut-{at}", 0] if v == whole else v for k, v in n["inputs"].items()}
        out |= {
            f"cut-{at}-size": {"class_type": "GetImageSize", "inputs": {"image": whole}},
            f"cut-{at}-plain": {"class_type": "EmptyImage", "inputs": {"width": [f"cut-{at}-size", 0], "height": [f"cut-{at}-size", 1], "batch_size": 1, "color": 0x9A9A9A}},
            f"cut-{at}-mask": {"class_type": "RemoveBackground", "inputs": {"bg_removal_model": ["cut", 0], "image": whole}},
            f"cut-{at}": {"class_type": "ImageCompositeMasked", "inputs": {"destination": [f"cut-{at}-plain", 0], "source": whole, "x": 0, "y": 0, "resize_source": False, "mask": [f"cut-{at}-mask", 0]}}}
    return out
