from __future__ import annotations

import sqlite3


def up(c: sqlite3.Connection) -> None:
    """Two indexes added to the schema after databases were made with it: an image deleted for good finds its
    moves, and the pages hear of new scores, without reading a whole table."""
    have = {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    if "moves" in have:
        c.execute("CREATE INDEX IF NOT EXISTS ix_moves_image ON moves(image_id)")
    if "scores" in have:
        c.execute("CREATE INDEX IF NOT EXISTS ix_scores_at ON scores(at)")
