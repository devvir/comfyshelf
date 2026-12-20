from __future__ import annotations

import json
import sqlite3


def up(c: sqlite3.Connection) -> None:
    """Inspect jobs queued before jobs had lanes get theirs: side for Counts alone, inspect for any other. The card
    kept for Inspect and the side engines then take them wherever they are in line, as they take new ones."""
    rows = c.execute("""SELECT q.id, i.checkers FROM queue q JOIN inspect_jobs i ON i.prompt_id = q.id
                        WHERE q.state = 'waiting' AND q.lane IS NULL""").fetchall()
    for pid, checkers in rows:
        try:
            quick = all(o.get("checker") == "counts" for o in json.loads(checkers or "{}").values())
        except (ValueError, AttributeError):
            continue
        c.execute("UPDATE queue SET lane = ? WHERE id = ?", ("side" if quick else "inspect", pid))
