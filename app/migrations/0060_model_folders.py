from __future__ import annotations

import sqlite3


def up(c: sqlite3.Connection) -> None:
    """The model archive became model folders with roles. The archive folder becomes folder 2: a backup when every
    model was copied to it, else an archive. The size limit becomes the built-in folder's max size."""
    get = lambda k: (r := c.execute("SELECT value FROM settings WHERE key = ?", (f"pref:models.archive.{k}",)).fetchone()) and r[0]  # noqa: E731
    folder, copy_all = get("folder"), get("copy_all")
    if folder is not None:
        c.execute("INSERT OR IGNORE INTO settings (key, value) VALUES ('pref:models.folder2.folder', ?)", (folder,))
        # copy_all was on unless turned off (true by default): stored as JSON
        role = '"archive"' if copy_all in ("false", "0") else '"backup"'
        c.execute("INSERT OR IGNORE INTO settings (key, value) VALUES ('pref:models.folder2.role', ?)", (role,))
    c.execute("UPDATE OR IGNORE settings SET key = 'pref:models.builtin.max_gb' WHERE key = 'pref:models.archive.limit_gb'")
    c.execute("UPDATE OR IGNORE settings SET key = 'pref:models.archiving.unused_days' WHERE key = 'pref:models.archive.unused_days'")
    c.execute("DELETE FROM settings WHERE key LIKE 'pref:models.archive.%'")
