from __future__ import annotations

import sqlite3


def up(c: sqlite3.Connection) -> None:
    """P-H3 is no longer a family of its own: its model is MiniMax H3's video model, and its workflow one of MiniMax
    H3's. What was filed as P-H3 (images, and models said to be P-H3) is MiniMax H3's."""
    tables = {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    for t in ("images", "models", "model_archive"):
        if t in tables and "family" in [r[1] for r in c.execute(f"PRAGMA table_info({t})")]:
            c.execute(f"UPDATE {t} SET family = 'minimax_h3' WHERE family = 'p_h3'")
    c.execute("UPDATE settings SET value = 'minimax_h3' WHERE key LIKE 'family:%' AND value = 'p_h3'")
