from __future__ import annotations

import sqlite3


def up(c: sqlite3.Connection) -> None:
    """How long a job took, with the kind of card that ran it: on a machine with different cards, each kind's own
    durations make its estimates."""
    if "card" not in {r[1] for r in c.execute("PRAGMA table_info(durations)")}:
        c.execute("ALTER TABLE durations ADD COLUMN card TEXT")
