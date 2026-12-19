from __future__ import annotations

import sqlite3


def up(c: sqlite3.Connection) -> None:
    """A video's thumbnail is now a frame a third of the way in, not near its start (an image-to-video's start is
    the picture it began from). The thumbnails made the old way are deleted: each is made again when next shown."""
    from .. import thumbs
    from ..context import settings
    for (sha,) in c.execute("SELECT DISTINCT sha256 FROM images WHERE kind = 'videos'").fetchall():
        for size in (thumbs.SIZE, thumbs.PREVIEW):
            thumbs.path_of(settings.thumb_dir, sha, size).unlink(missing_ok=True)
