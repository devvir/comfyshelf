from __future__ import annotations

import json
import sqlite3


def up(c: sqlite3.Connection) -> None:
    """Convert to video menus already set by their users get the long video entries too (a menu left at its default
    has them already)."""
    from app.prefs import LONG_VIDEOS
    for key, value in c.execute("SELECT key, value FROM settings WHERE key LIKE 'pref%convert.menu.entries'").fetchall():
        try:
            entries = json.loads(value)
        except ValueError:
            continue
        have = {e.get("path") for e in entries if isinstance(e, dict)}
        new = [e for e in LONG_VIDEOS if e["path"] not in have][:max(0, 20 - len(entries))]
        if new:
            c.execute("UPDATE settings SET value = ? WHERE key = ?", (json.dumps(entries + new), key))
