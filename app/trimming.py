"""A video trimmed in the side panel: the part between a start and an end, as a new video in the original's place.
The original is kept as its artifact (Before trimming), so Restore brings it back. The trimmed video keeps what the
original was made with (its metadata, its job and so its artifacts) and what was given to it (stars, tags...)."""
from __future__ import annotations

import os
import re
import sqlite3
import uuid
from pathlib import Path

from . import artifacts, events, media
from .states import IMG


def trim(c: sqlite3.Connection, settings, iid: int, start: float, end: float, keep: bool = False) -> int:
    """The trimmed video's id. keep: the video before stays in the gallery too (its artifact either way)."""
    from . import arrival
    from .scanner import sha256_file
    r = c.execute(f"SELECT * FROM images WHERE id = ? AND missing = {IMG.PRESENT}", (iid,)).fetchone()
    if r is None or not media.is_video(r["path"]) or not Path(r["path"]).is_file():
        raise ValueError("Only a video in the gallery can be trimmed.")
    if end <= start:
        raise ValueError("The end must come after the start.")
    src = Path(r["path"])
    # its name without the job's mark: the job is given below, so arriving it is not taken for that job's new image
    stem = re.sub(r"~[0-9a-f]{8}(?=_\d+_)", "", src.stem)
    dest, k = src.with_name(f"{stem} trimmed.mp4"), 2
    while dest.exists():
        dest, k = src.with_name(f"{stem} trimmed {k}.mp4"), k + 1
    media.trim(src, dest, start, end)
    st = src.stat()
    os.utime(dest, ns=(st.st_atime_ns, st.st_mtime_ns))  # made when the original was: it takes the original's place by date
    sha = sha256_file(dest)
    # what was given to the original (its stars, its own tags...) is the trimmed video's too
    c.execute("""INSERT OR IGNORE INTO attribute_values(profile, attr, kind, target, value, at)
                 SELECT profile, attr, kind, ?, value, at FROM attribute_values WHERE kind = 'image' AND target = ? AND profile = ?""",
              (sha, r["sha256"], r["profile"]))
    told = events.Batch()
    new, _ = arrival.new_image(c, dest, sha, dest.stat(), r["profile"], told)
    job = r["job"] or f"trim-{uuid.uuid4().hex}"  # a video no job made: its own, so its artifacts are found
    c.execute("UPDATE images SET job = ? WHERE id = ?", (job, new))
    if not r["job"]:
        c.execute("UPDATE images SET job = ? WHERE id = ?", (job, iid))
    c.commit()
    told.flush()
    artifacts.keep_original(c, settings, iid, job, "original", "Before trimming", stay=keep)  # Restore brings it back
    return new
