"""Thumbnails (448 px WebP, by content hash, in .shelf/app/thumbs). Each is made once, in the background, as a
reaction to its image arriving (a job finished, a file found): listeners/thumbnails.py asks for it (want), and this
file's worker makes it a moment later, the newest first. Nothing else waits on that: a scan records what is on
disk and goes on, and the image is in the gallery at once.

Two more ways cover what that misses. The /thumb route makes one on the spot when the page asks before the worker
got to it. And after every full scan the worker walks the library for images without one (the library as it was
before ComfyShelf, or thumbnails deleted outside it)."""
from __future__ import annotations

import collections
import logging
import os
import threading
import time
from pathlib import Path


from . import db, media
from .states import IMG

log = logging.getLogger(__name__)
SIZE = 448
PREVIEW = 1600  # a lighter picture for a small screen: about a twentieth of the file, sharp until zoomed in


FRAMES = 8    # a video's frames along the side panel's strip (Trim), evenly spaced
FRAME_SIZE = 240


def path_of(thumb_dir: Path, sha: str, size: int = SIZE) -> Path:
    return (thumb_dir if size == SIZE else thumb_dir / f"w{size}") / sha[:2] / f"{sha}.webp"


def frame_path(thumb_dir: Path, sha: str, i: int, n: int = FRAMES) -> Path:
    return thumb_dir / "frames" / sha[:2] / f"{sha}-{n}-{i}.webp"


def frame(thumb_dir: Path, video: Path, sha: str, i: int, n: int = FRAMES) -> Path:
    """The i-th of n frames of a video, evenly spaced (the middle of each n-th), made now if it isn't there."""
    t = frame_path(thumb_dir, sha, i, n)
    if not t.exists():
        t.parent.mkdir(parents=True, exist_ok=True)
        tmp = t.with_name(f".{t.name}.{os.getpid()}.{threading.get_ident()}.tmp")
        try:
            with media.picture(video, (i + 0.5) / n) as im:
                im.thumbnail((FRAME_SIZE, FRAME_SIZE))
                im.convert("RGB").save(tmp, "WEBP", quality=80)
            os.replace(tmp, t)
        finally:
            tmp.unlink(missing_ok=True)
    return t


def make(thumb_dir: Path, image: Path, sha: str, size: int = SIZE) -> Path:
    """The thumbnail of this file (or a larger picture of it: size), made now if it isn't there."""
    t = path_of(thumb_dir, sha, size)
    if not t.exists():
        t.parent.mkdir(parents=True, exist_ok=True)
        tmp = t.with_name(f".{t.name}.{os.getpid()}.{threading.get_ident()}.tmp")  # never a half-written file under the real name: it is cached for a year
        try:
            with media.picture(image) as im:  # a video: a frame a third of the way in
                im.draft("RGB", (size * 2, size * 2))  # JPEGs decode small; PNGs are read whole
                im.thumbnail((size, size))
                im.convert("RGB").save(tmp, "WEBP", quality=82 if size == SIZE else 88)
            os.replace(tmp, t)
        finally:
            tmp.unlink(missing_ok=True)
    return t


_wanted: collections.deque[int] = collections.deque(maxlen=5000)  # images that just arrived, by id (more at once: a scan of a library, which the walk below covers)


def want(image_id: int) -> None:
    """This image's thumbnail is to be made: soon, by the worker. Returns at once."""
    _wanted.append(image_id)


def arrivals(thumb_dir: Path, batch: int = 20) -> int:
    """Thumbnails for some of the images that arrived, the newest first; how many images were seen to."""
    c, seen = db.connect(), 0
    while _wanted and seen < batch:
        iid = _wanted.pop()
        seen += 1
        r = c.execute(f"SELECT path, sha256 FROM images WHERE id = ? AND missing IN ({IMG.PRESENT}, {IMG.TRASHED}, {IMG.OWNED})", (iid,)).fetchone()
        if r:
            try:
                make(thumb_dir, Path(r["path"]), r["sha256"])
            except Exception as e:  # a broken file: skipped, the page shows what it can
                log.debug("no thumbnail for %s: %s", r["path"], e)
    return seen


def backfill(thumb_dir: Path, batch: int = 20) -> int:
    """Some images without a thumbnail get one (newest first); how many were made. The pass remembers where it
    got to (a setting), so one walk over the library suffices, and a new rescan starts another."""
    c = db.connect()
    before = db.get_setting(c, "thumbs_before")
    rows = c.execute(f"SELECT id, path, sha256 FROM images WHERE missing IN ({IMG.PRESENT}, {IMG.TRASHED}, {IMG.OWNED}) AND (? IS NULL OR id < ?) ORDER BY id DESC LIMIT ?",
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
    """A quiet loop: the thumbnails of the images that just arrived, then a few at a time for the images found
    without one; idle once that walk is done (restarted by a full rescan, which resets the mark)."""
    from .workers import Loop

    def tick():
        if arrivals(settings.thumb_dir):  # what just arrived comes first
            return
        c = db.connect()
        if db.get_setting(c, "thumbs_before") == "0":
            return
        if backfill(settings.thumb_dir) == 0:
            time.sleep(0.2)

    return Loop("thumbs", lambda: 0.05 if _wanted else 0.5, tick)  # no pause while images are arriving
