from __future__ import annotations

import json
import sqlite3

LONG_VIDEOS = [
    {"path": "local:shelf/Video/wan22_long_video_svi.json",
     "name": "Long video, a prompt per part",
     "description": "Any length, in parts of about 5 seconds, each with its own prompt. The same person and clothes from start to end. Wan 2.2 with SVI."},
    {"path": "local:shelf/Video/wan22_long_story_svi.json",
     "name": "Long story from your words",
     "description": "Any length, told once in your own words. The story is split into parts of about 5 seconds. The same person and clothes from start to end. Wan 2.2 with SVI."},
]


def up(c: sqlite3.Connection) -> None:
    """Convert to video menus already set by their users get the long video entries too (a menu left at its default
    has them already)."""
    for key, value in c.execute("SELECT key, value FROM settings WHERE key LIKE 'pref%convert.menu.entries'").fetchall():
        try:
            entries = json.loads(value)
        except ValueError:
            continue
        have = {e.get("path") for e in entries if isinstance(e, dict)}
        new = [e for e in LONG_VIDEOS if e["path"] not in have][:max(0, 20 - len(entries))]
        if new:
            c.execute("UPDATE settings SET value = ? WHERE key = ?", (json.dumps(entries + new), key))
