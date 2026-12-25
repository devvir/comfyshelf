from __future__ import annotations

import json
import sqlite3

FAST_H3_VIDEOS = [
    {"path": "local:shelf/Video/fasth3_image_to_video.json",
     "name": "MiniMax H3 fast, with sound",
     "description": "FastH3: MiniMax H3 in 8 steps, a few times faster. About 5 seconds with stereo sound."},
]


def up(c: sqlite3.Connection) -> None:
    """Convert to video menus already set by their users get the FastH3 entry too (a menu left at its default has it
    already)."""
    for key, value in c.execute("SELECT key, value FROM settings WHERE key LIKE 'pref%convert.menu.entries'").fetchall():
        try:
            entries = json.loads(value)
        except ValueError:
            continue
        have = {e.get("path") for e in entries if isinstance(e, dict)}
        new = [e for e in FAST_H3_VIDEOS if e["path"] not in have][:max(0, 20 - len(entries))]
        if new:
            c.execute("UPDATE settings SET value = ? WHERE key = ?", (json.dumps(entries + new), key))
