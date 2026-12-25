from __future__ import annotations

import json
import sqlite3

H3_VIDEOS = [
    {"path": "local:shelf/Video/h3_image_to_video.json",
     "name": "MiniMax H3, with sound",
     "description": "About 5 seconds with stereo sound. Describe what happens in order, the camera and the audio."},
    {"path": "local:shelf/Video/h3_long_video.json",
     "name": "Long video with sound (MiniMax H3)",
     "description": "Up to about a minute with stereo sound, made as one video with no seams. The prompt is written in numbered parts, one for each stretch of the video. New task can split a story into parts."},
]


def up(c: sqlite3.Connection) -> None:
    """Convert to video menus already set by their users get the MiniMax H3 entries too (a menu left at its default
    has them already)."""
    for key, value in c.execute("SELECT key, value FROM settings WHERE key LIKE 'pref%convert.menu.entries'").fetchall():
        try:
            entries = json.loads(value)
        except ValueError:
            continue
        have = {e.get("path") for e in entries if isinstance(e, dict)}
        new = [e for e in H3_VIDEOS if e["path"] not in have][:max(0, 20 - len(entries))]
        if new:
            c.execute("UPDATE settings SET value = ? WHERE key = ?", (json.dumps(entries + new), key))
