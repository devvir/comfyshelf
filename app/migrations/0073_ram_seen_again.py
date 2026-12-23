from __future__ import annotations

import sqlite3


def up(c: sqlite3.Connection) -> None:
    """What was learned of the machine's memory per set of models is forgotten: the engines counted the model files
    they read through the system's cache as their own, so the figures were too large (two engines on the same Wan
    models looked like more than the machine has). They are learned again from what an engine alone holds."""
    c.execute("DELETE FROM needs WHERE peak = 0")
    c.execute("UPDATE needs SET ram = NULL")
