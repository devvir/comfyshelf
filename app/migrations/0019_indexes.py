from __future__ import annotations

import sqlite3

from ..db import MORE_INDEXES, run


def up(c: sqlite3.Connection) -> None:
    """Indexes for what grew slow in a large library: a model file's family, the newest durations, moves by batch and source."""
    c.execute("CREATE INDEX IF NOT EXISTS ix_images_model_family ON images(model_file, family)")
    run(c, MORE_INDEXES)
