"""Thumbnails (448 px WebP, by content hash, in .shelf/app/thumbs). Each is made once: the moment the page first
asks for it (the /thumb route), or before that by a quiet background pass that walks the library after every full
scan. A scan never makes them: it records what is on disk, thousands of files in the time a few hundred thumbnails
take, and the images are in the gallery at once."""
from __future__ import annotations

import logging
import os
import threading
import time
from pathlib import Path

from PIL import Image

from . import db
from .states import IMG

log = logging.getLogger(__name__)
SIZE = 448
PREVIEW = 1600  # a lighter picture for a small screen: about a twentieth of the file, sharp until zoomed in


def path_of(thumb_dir: Path, sha: str, size: int = SIZE) -> Path:
    return (thumb_dir if size == SIZE else thumb_dir / f"w{size}") / sha[:2] / f"{sha}.webp"


def make(thumb_dir: Path, image: Path, sha: str, size: int = SIZE) -> Path:
    """The thumbnail of this file (or a larger picture of it: size), made now if it isn't there."""
    t = path_of(thumb_dir, sha, size)
    if not t.exists():
        t.parent.mkdir(parents=True, exist_ok=True)
        tmp = t.with_name(f".{t.name}.{os.getpid()}.{threading.get_ident()}.tmp")  # never a half-written file under the real name: it is cached for a year
        try:
            with Image.open(image) as im:
                im.draft("RGB", (size * 2, size * 2))  # JPEGs decode small; PNGs are read whole
                im.thumbnail((size, size))
                im.convert("RGB").save(tmp, "WEBP", quality=82 if size == SIZE else 88)
            os.replace(tmp, t)
        finally:
            tmp.unlink(missing_ok=True)
    return t


def backfill(thumb_dir: Path, batch: int = 20) -> int:
    """Some images without a thumbnail get one (newest first); how many were made. The pass remembers where it
    got to (a setting), so one walk over the library suffices, and a new rescan starts another."""
    c = db.connect()
    before = db.get_setting(c, "thumbs_before")
    rows = c.execute(f"SELECT id, path, sha256 FROM images WHERE missing IN ({IMG.PRESENT}, {IMG.TRASHED}) AND (? IS NULL OR id < ?) ORDER BY id DESC LIMIT ?",
                     (before, before, batch * 5)).fetchall()
    made, last = 0, None
    for r in rows:
        last = r["id"]
        if path_of(thumb_dir, r["sha256"]).exists():
            continue
        try:
            make(thumb_dir, Path(r["path"]), r["sha256"])
            made += 1
        except Exception as e:  # a broken file: skipped, the page shows what it can
            log.debug("no thumbnail for %s: %s", r["path"], e)
        if made >= batch:
            break
    db.set_setting(c, "thumbs_before", str(last) if rows else "0")  # "0": the walk is done
    c.commit()
    return made


def worker(settings):
    """A quiet loop: a few thumbnails at a time while there are images without one; idle once the walk is done
    (restarted by a full rescan, which resets the mark)."""
    from .workers import Loop

    def tick():
        c = db.connect()
        if db.get_setting(c, "thumbs_before") == "0":
            return
        if backfill(settings.thumb_dir) == 0:
            time.sleep(0.2)

    return Loop("thumbs", 0.5, tick)
