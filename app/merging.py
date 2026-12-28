"""Videos merged into one: several videos of the gallery, each whole or a part of it, one after another as a new
video beside the first. The videos merged stay as they are. The new video is the first one's in what it carries:
the prompt and workflow it was made with, and what was given to it (its own collection, tags, stars)."""
from __future__ import annotations

import re
import sqlite3
from pathlib import Path

from . import events, media
from .states import IMG

FITS = ("crop", "bars")  # a video of another size than the first: filled and cut, or whole with black bars


def merge(c: sqlite3.Connection, profile: int, parts: list[tuple[int | str, float | None, float | None]], fit: str = "crop",
          name: str | None = None, metadata: dict[str, str] | None = None, job: str | None = None, like: str | None = None) -> int:
    """The merged video's id. parts: each video's id ("artifact:12" for one kept as an artifact) with the part of it to use (seconds; None: from its start, to
    its end), in the order they follow each other. name: the new file's (without it, the first video's, merged).
    metadata: what it says it was made with, in place of the first video's. job: what its artifacts are found by. like: the
    hash of the file whose stars, tags and other values it is given, in place of the first video's."""
    if len(parts) < 2:
        raise ValueError("Choose at least two videos to merge.")
    if fit not in FITS:
        raise ValueError("Unknown way to fit a video of another size.")
    rows = []
    for iid, start, end in parts:
        kept = isinstance(iid, str)
        r = (c.execute("SELECT * FROM artifacts WHERE id = ? AND profile = ?", (int(iid.removeprefix("artifact:")), profile)) if kept else
             c.execute(f"SELECT * FROM images WHERE id = ? AND profile = ? AND missing = {IMG.PRESENT}", (iid, profile))).fetchone()
        if r is None or not media.is_video(r["path"]) or not Path(r["path"]).is_file():
            raise ValueError("Only videos in the gallery can be merged. One of them is no longer there.")
        if start is not None and end is not None and end <= start:
            raise ValueError("A video's end must come after its start.")
        rows.append(r)
    src = Path(rows[0]["path"])
    if isinstance(parts[0][0], str):  # beside where it was in the gallery
        src = Path(rows[0]["source_path"] or src)
        src.parent.mkdir(parents=True, exist_ok=True)
    stem = name or re.sub(r"~[0-9a-f]{8}(?=_\d+_)", "", src.stem) + " merged"  # (without the job's mark: the merged video is not that job's new image)
    dest, k = src.with_name(f"{stem}.mp4"), 2
    while dest.exists():
        dest, k = src.with_name(f"{stem} {k}.mp4"), k + 1
    media.merge([(r["path"], start, end) for r, (_, start, end) in zip(rows, parts)], dest, fit, metadata)
    return filed(c, profile, dest, like or rows[0]["sha256"], job)


def filed(c: sqlite3.Connection, profile: int, dest: Path, like: str | None, job: str | None) -> int:
    """A video ComfyShelf wrote itself (several merged, the pieces of one joined) taken into the gallery where it is. Its id.
    like: the hash of the file whose stars, tags and other values it is given. job: what its artifacts are found by."""
    from . import arrival
    from . import hashes
    sha = hashes.of_file(dest)
    if like:
        c.execute("""INSERT OR IGNORE INTO attribute_values(profile, attr, kind, target, value, at)
                     SELECT profile, attr, kind, ?, value, at FROM attribute_values WHERE kind = 'image' AND target = ? AND profile = ?""",
                  (sha, like, profile))
    told = events.Batch()
    new, _ = arrival.new_image(c, dest, sha, dest.stat(), profile, told)
    if job:
        c.execute("UPDATE images SET job = ? WHERE id = ?", (job, new))
    c.commit()
    told.flush()
    return new
