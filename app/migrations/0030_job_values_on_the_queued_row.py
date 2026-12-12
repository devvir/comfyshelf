from __future__ import annotations

import json
import sqlite3


def up(c: sqlite3.Connection) -> None:
    """What a job gives its image of its own (stars, tags saying what was done to it, an attribute set on images)
    was kept in its submission. A job waiting or running keeps them as the own values of its queued row now
    (jobvalues.py), like any image's. The submission's column goes."""
    import time as _t
    if "labels" not in {r[1] for r in c.execute("PRAGMA table_info(submissions)")}:
        return
    rows = c.execute("""SELECT s.prompt_id, s.labels, q.profile FROM submissions s JOIN queue q ON q.id = s.prompt_id
                        WHERE q.state IN ('waiting', 'running') AND s.labels IS NOT NULL ORDER BY s.id""").fetchall()
    for pid, given, profile in rows:
        try:
            got = json.loads(given)
        except ValueError:
            continue
        if not isinstance(got, dict):
            continue
        for attr, v in got.items():
            vals = v if isinstance(v, list) else [v]
            if attr == "collection" or (attr == "tags" and not any(str(t).startswith("enhanced-") for t in vals)):
                continue  # the prompt's (migration 27 gave them to it)
            c.execute("DELETE FROM attribute_values WHERE profile = ? AND attr = ? AND kind = 'image' AND target = ?", (profile, attr, "job-" + pid))
            for x in vals:
                if isinstance(x, (str, int, float)) and x != "":
                    c.execute("INSERT OR IGNORE INTO attribute_values (profile, attr, kind, target, value, at) VALUES (?, ?, 'image', ?, ?, ?)",
                              (profile, attr, "job-" + pid, x, _t.time()))
    c.execute("ALTER TABLE submissions DROP COLUMN labels")
