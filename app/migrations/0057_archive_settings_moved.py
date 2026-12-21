from __future__ import annotations

import sqlite3


def up(c: sqlite3.Connection) -> None:
    """The model archive's settings moved from the ComfyUI page to the Models page (Tools > Models): the values set
    keep their new names."""
    for k in ("folder", "copy_all", "limit_gb"):
        c.execute("UPDATE OR IGNORE settings SET key = ? WHERE key = ?", (f"pref:models.archive.{k}", f"pref:comfy.archive.{k}"))
