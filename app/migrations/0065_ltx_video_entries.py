from __future__ import annotations

import json
import sqlite3

LTX_VIDEOS = [
    {"path": "local:shelf/Video/ltx25_image_to_video.json",
     "name": "LTX-2.5, with sound",
     "description": "About 5 seconds with its sound: voices, the place, music. Describe what moves and what is heard."},
    {"path": "local:shelf/Video/ltx25_long_video.json",
     "name": "Long video with sound (LTX-2.5)",
     "description": "Any length with its sound, in parts of 8 seconds, each with its own prompt. The motion goes on from part to part."},
]


def up(c: sqlite3.Connection) -> None:
    """Convert to video menus already set by their users get the LTX-2.5 entries too (a menu left at its default
    has them already)."""
    for key, value in c.execute("SELECT key, value FROM settings WHERE key LIKE 'pref%convert.menu.entries'").fetchall():
        try:
            entries = json.loads(value)
        except ValueError:
            continue
        have = {e.get("path") for e in entries if isinstance(e, dict)}
        new = [e for e in LTX_VIDEOS if e["path"] not in have][:max(0, 20 - len(entries))]
        if new:
            c.execute("UPDATE settings SET value = ? WHERE key = ?", (json.dumps(entries + new), key))
