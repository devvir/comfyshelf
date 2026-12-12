from __future__ import annotations

import sqlite3

from ..db import remember_prompt


def up(c: sqlite3.Connection) -> None:
    """A prompt is the one place its collection, tags and other attributes set on the prompt live: jobs waiting to
    run no longer carry their own. A job's value goes to its prompt when the prompt has none, and the job drops it
    either way. Tags saying what was done to an image (enhanced-face...) stay with the job: they are its image's."""
    import json
    import time as _t
    from .. import comfymeta
    rows = c.execute("""SELECT s.prompt_id, s.labels, s.profile, q.graph FROM submissions s JOIN queue q ON q.id = s.prompt_id
                        WHERE q.state IN ('waiting', 'running') AND s.labels IS NOT NULL""").fetchall()
    for pid, given, profile, graph in rows:
        try:
            got, meta = json.loads(given), comfymeta.parse_graph(json.loads(graph))
        except Exception:  # noqa: BLE001 - a job we cannot read is left as it is
            continue
        h = meta.get("prompt_hash")
        if not isinstance(got, dict) or not h:
            continue
        keep = {}
        for k, v in got.items():
            on_prompt = k in ("collection", "tags") or c.execute(
                "SELECT 1 FROM attribute_values WHERE attr = ? AND kind = 'prompt' LIMIT 1", (k,)).fetchone()
            if not on_prompt:
                keep[k] = v
                continue
            vals = [x for x in (v if isinstance(v, list) else [v]) if x not in (None, "")]
            if k == "tags" and any(str(t).startswith("enhanced-") for t in vals):
                keep[k] = v
                vals = [t for t in vals if not str(t).startswith("enhanced-")]
            if vals and not c.execute("SELECT 1 FROM attribute_values WHERE profile = ? AND attr = ? AND kind = 'prompt' AND target = ? AND value IS NOT NULL",
                                      (profile, k, h)).fetchone():
                remember_prompt(c, meta, profile)
                c.execute("DELETE FROM attribute_values WHERE profile = ? AND attr = ? AND kind = 'prompt' AND target = ?", (profile, k, h))
                c.executemany("INSERT OR IGNORE INTO attribute_values (profile, attr, kind, target, value, at) VALUES (?, ?, 'prompt', ?, ?, ?)",
                              [(profile, k, h, x, _t.time()) for x in vals])
        if keep != got:
            c.execute("UPDATE submissions SET labels = ? WHERE prompt_id = ?", (json.dumps(keep) if keep else None, pid))
