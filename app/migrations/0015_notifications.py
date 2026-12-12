from __future__ import annotations

import sqlite3

from ..db import run


def up(c: sqlite3.Connection) -> None:
    """Devices that turned notifications on, and the events each user changed (notify.py)."""
    from .. import notify
    run(c, notify.TABLE)
