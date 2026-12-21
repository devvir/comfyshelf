from __future__ import annotations

import json
import sqlite3


def up(c: sqlite3.Connection) -> None:
    """Enhance's "Original as artifact" became "Original stays in the gallery" (the original is an artifact either
    way): a value set keeps its meaning, the other way round. The same for a video before an extension."""
    for old, new in (("original_artifact", "original_in_gallery"), ("extended_artifact", "extended_in_gallery")):
        r = c.execute("SELECT value FROM settings WHERE key = ?", (f"pref:enhance.result.{old}",)).fetchone()
        if r is not None:
            try:
                was = bool(json.loads(r[0]))
            except ValueError:
                was = True
            c.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (f"pref:enhance.result.{new}", json.dumps(not was)))
            c.execute("DELETE FROM settings WHERE key = ?", (f"pref:enhance.result.{old}",))
