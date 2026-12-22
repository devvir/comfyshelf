from __future__ import annotations

import sqlite3


def up(c: sqlite3.Connection) -> None:
    """Moves that failed because an older check took a whole file for an incomplete one (a header it could not read)
    are forgotten: the background asks again for those still needed, and the check now tells such files apart."""
    c.execute("DELETE FROM model_moves WHERE error LIKE '% is incomplete, so it was not %'")
