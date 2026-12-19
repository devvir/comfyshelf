from __future__ import annotations

import json
import sqlite3


def up(c: sqlite3.Connection) -> None:
    """A sampler that adds no noise (the second pass of Wan 2.2, a refiner going on from the first) no longer has
    its seed in a job's signature: it is never used. The signatures kept for workflows with such a sampler are worked
    out again, so a job made before is still known as made."""
    from ..workflow import signature

    def again(graph_json: str | None) -> str | None:
        try:
            return signature(json.loads(graph_json)) if graph_json else None
        except (ValueError, TypeError, KeyError, AttributeError):
            return None

    for iid, gj in c.execute("SELECT id, graph_json FROM images WHERE graph_json LIKE '%add_noise%'").fetchall():
        if (sig := again(gj)) is not None:
            c.execute("UPDATE images SET gen_sig = ? WHERE id = ?", (sig, iid))
    for sid, gj in c.execute("SELECT s.id, q.graph FROM submissions s JOIN queue q ON q.id = s.prompt_id "
                             "WHERE q.graph LIKE '%add_noise%'").fetchall():
        if (sig := again(gj)) is not None:
            c.execute("UPDATE submissions SET gen_sig = ? WHERE id = ?", (sig, sid))
