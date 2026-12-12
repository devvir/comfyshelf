from __future__ import annotations

import json
import sqlite3

from ..db import remember_prompt


def up(c: sqlite3.Connection) -> None:
    """Jobs queued from an image whose collection or tags were its own (an override) while their prompt had none:
    the prompt takes them from that image now, as a new job does (generate._takes), so the job's images go where
    their source is."""
    import time as _t
    from .. import comfymeta
    rows = c.execute("""SELECT q.graph, q.profile, i.sha256 FROM submissions s JOIN queue q ON q.id = s.prompt_id
                        JOIN images i ON i.id = s.source_id WHERE q.state IN ('waiting', 'running')""").fetchall()
    for graph, profile, sha in rows:
        try:
            meta = comfymeta.parse_graph(json.loads(graph))
        except Exception:  # noqa: BLE001 - a job we cannot read is left as it is
            continue
        h = meta.get("prompt_hash")
        if not h:
            continue
        for attr in ("collection", "tags"):
            own = [r[0] for r in c.execute("SELECT value FROM attribute_values WHERE profile = ? AND attr = ? AND kind = 'image' AND target = ? AND value IS NOT NULL",
                                           (profile, attr, sha))]
            if attr == "tags":
                own = [t for t in own if not str(t).startswith("enhanced-")]
            if own and not c.execute("SELECT 1 FROM attribute_values WHERE profile = ? AND attr = ? AND kind = 'prompt' AND target = ? AND value IS NOT NULL",
                                     (profile, attr, h)).fetchone():
                remember_prompt(c, meta, profile)
                c.executemany("INSERT OR IGNORE INTO attribute_values (profile, attr, kind, target, value, at) VALUES (?, ?, 'prompt', ?, ?, ?)",
                              [(profile, attr, h, v, _t.time()) for v in own])
