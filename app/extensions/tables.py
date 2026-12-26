"""The tables of an extension. Its server code has MIGRATIONS, a list of functions of the database: the first makes its
tables, each later one changes what the one before left. How many it has had is kept by its id, so each runs once, in
order. Switched off or removed, its tables stay with what is in them."""
from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from . import Extension


def migrate(e: "Extension") -> None:
    from .. import db
    steps = list(getattr(e.code, "MIGRATIONS", ()) or ())
    if not steps:
        return
    c = db.connect()
    c.execute("CREATE TABLE IF NOT EXISTS extension_tables (id TEXT PRIMARY KEY, version INTEGER NOT NULL)")
    r = c.execute("SELECT version FROM extension_tables WHERE id = ?", (e.id,)).fetchone()
    had = r["version"] if r else 0
    if had > len(steps):
        raise RuntimeError("its tables were made by a newer version of it")
    for k in range(had, len(steps)):
        steps[k](c)
        c.execute("INSERT INTO extension_tables (id, version) VALUES (?, ?) ON CONFLICT (id) DO UPDATE SET version = excluded.version", (e.id, k + 1))
        c.commit()
