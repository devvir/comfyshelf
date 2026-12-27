"""Files of one's own added to the library: a scanned photograph, a picture or a video made elsewhere.

A file added is put where the engine puts a new result, in the space's staging folder. From there it is one more
arrival: the watcher reads it, files it in its collection's folder and tells the pages (arrival.py), so nothing about
a library file is decided here a second time.

The library holds PNG pictures and videos. A picture in another format (a JPEG from a phone or a scanner) is saved
as a PNG, turned the way its camera said, every pixel as it was decoded. A PNG keeps what it carries: a picture made
with ComfyUI elsewhere arrives with its workflow. The collection chosen is written into the picture the way a job
names the collection of its files (arrival.sent_with), so it is filed there at once."""
from __future__ import annotations

import hashlib
import io
import json
import re
import secrets
import time
from pathlib import Path

from . import kinds, whole
from .config import STAGING

PICTURES = (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff", ".gif")
MOST = 4 * 1024 ** 3  # bytes of one file


class NotAdded(ValueError):
    """Why a file was not added, as a sentence."""


def _png(data: bytes, said: dict | None) -> bytes:
    """The picture as a PNG: its own bytes when it is one and nothing is to be written into it, else saved again with
    what it carried (its workflow) and what is said of it."""
    from PIL import Image, ImageOps
    from PIL.PngImagePlugin import PngInfo
    try:
        im = Image.open(io.BytesIO(data))
        im.load()
    except Exception:  # noqa: BLE001 - not a picture PIL reads
        raise NotAdded("The file is not a picture ComfyShelf can read.") from None
    is_png = im.format == "PNG"
    if is_png and not said:
        return data
    carried = dict(getattr(im, "text", {}) or {}) if is_png else {}
    if not is_png:
        im = ImageOps.exif_transpose(im)
    if im.mode not in ("RGB", "RGBA", "L", "LA"):
        im = im.convert("RGBA" if "A" in im.getbands() or "transparency" in im.info else "RGB")
    info = PngInfo()
    for k, v in carried.items():
        if k != "comfyshelf":
            info.add_text(k, v)
    if said:
        info.add_text("comfyshelf", json.dumps({"labels": {"added": said}}))
    out = io.BytesIO()
    im.save(out, "PNG", pnginfo=info)
    return out.getvalue()


def add(root: Path, slug: str, name: str, data: bytes, collection: str | None = None) -> tuple[str, str]:
    """The file put in the space's staging folder, for the watcher to file. Its name there (not kept: a filed file is
    named by its content), and its content's hash, which finds its image once it is read. Raises NotAdded."""
    if not data:
        raise NotAdded("The file is empty.")
    if len(data) > MOST:
        raise NotAdded("The file is larger than 4 GB.")
    ext = Path(name.replace("\\", "/").split("/")[-1]).suffix.lower()
    said = {"collection": collection.strip()} if collection and collection.strip() else None
    mark = f"{int(time.time() * 1000)}{secrets.randbelow(10 ** 6):06d}"  # digits: read as a file's counter (arrival.sent_with)
    folder = root / STAGING / slug
    if ext in PICTURES:
        dest = folder / f"cs-added_{mark}_.png"
        data = _png(data, said)
    elif (kind := kinds.of(name)) is not None:  # a video, or a kind an extension added: kept as it is
        stem = re.sub(r"[^A-Za-z0-9._-]+", "-", Path(name).stem).strip("-.")[:60] or kind.one.replace(" ", "-")
        dest = folder / f"{stem}-{mark}{ext}"
    else:
        raise NotAdded(f"{ext or 'This kind of file'} is not a kind of file ComfyShelf keeps.")
    folder.mkdir(parents=True, exist_ok=True)
    whole.write(dest, data)  # whole or not there: the watcher never reads half a file
    return dest.name, hashlib.sha256(data).hexdigest()
