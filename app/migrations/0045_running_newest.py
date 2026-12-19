from __future__ import annotations

import sqlite3


def up(c: sqlite3.Connection) -> None:
    """An image being generated stays the newest in date order: an image that arrives while it runs moves its time up
    (a trigger), and the ones running now are moved up to the newest image made."""
    from ..db import RUNNING_NEWEST, run
    run(c, RUNNING_NEWEST)  # the trigger as the schema has it (the same promise: a new database gets it from there)
    c.execute("""UPDATE images SET made_at = (SELECT MAX(j.made_at) FROM images j WHERE j.profile = images.profile AND j.missing != 3) + 0.001
                 WHERE missing = 3 AND made_at <= (SELECT MAX(j.made_at) FROM images j WHERE j.profile = images.profile AND j.missing != 3)""")
