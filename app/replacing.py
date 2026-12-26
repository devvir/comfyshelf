"""A file made from one of the library's that takes its place there: a video trimmed. The original is kept as the new
one's artifact, so Restore brings it back. The new file keeps what the original was made with (its metadata, its job and
so its artifacts) and what was given to it (stars, tags...)."""
from __future__ import annotations

import os
import re
import sqlite3
import uuid
from pathlib import Path

from . import artifacts, events
from .states import IMG


def beside(src: Path, word: str) -> Path:
    """A name for a file made from this one, beside it: "clip trimmed.mp4", "clip trimmed 2.mp4". Without the job's
    mark: the new file is given its job (take_place), so it is not taken for that job's own new file as it arrives."""
    stem = re.sub(r"~[0-9a-f]{8}(?=_\d+_)", "", src.stem)
    dest, k = src.with_name(f"{stem} {word}{src.suffix}"), 2
    while dest.exists():
        dest, k = src.with_name(f"{stem} {word} {k}{src.suffix}"), k + 1
    return dest


def take_place(c: sqlite3.Connection, settings, iid: int, new: Path, label: str, keep: bool = False) -> int:
    """This new file in the place of a library's (its id). label: what the original is called among its artifacts
    ("Before trimming"). keep: the original stays in the gallery too. The new one's id."""
    from . import arrival, hashes
    r = c.execute(f"SELECT * FROM images WHERE id = ? AND missing = {IMG.PRESENT}", (iid,)).fetchone()
    if r is None:
        raise ValueError("That file is no longer in the gallery.")
    st = Path(r["path"]).stat()
    os.utime(new, ns=(st.st_atime_ns, st.st_mtime_ns))  # made when the original was: it takes the original's place by date
    sha = hashes.of_file(new)
    # what was given to the original (its stars, its own tags...) is the new one's too
    c.execute("""INSERT OR IGNORE INTO attribute_values(profile, attr, kind, target, value, at)
                 SELECT profile, attr, kind, ?, value, at FROM attribute_values WHERE kind = 'image' AND target = ? AND profile = ?""",
              (sha, r["sha256"], r["profile"]))
    told = events.Batch()
    id, _ = arrival.new_image(c, new, sha, new.stat(), r["profile"], told)
    job = r["job"] or f"trim-{uuid.uuid4().hex}"  # a file no job made: its own, so its artifacts are found
    c.execute("UPDATE images SET job = ? WHERE id = ?", (job, id))
    if not r["job"]:
        c.execute("UPDATE images SET job = ? WHERE id = ?", (job, iid))
    c.commit()
    told.flush()
    artifacts.keep_original(c, settings, iid, job, "original", label, stay=keep)  # Restore brings it back
    return id
