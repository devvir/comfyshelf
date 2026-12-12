from __future__ import annotations

import sqlite3


def up(c: sqlite3.Connection) -> None:
    """How an image was enhanced was a tag of its own (enhanced-face), which made all its tags its own. It is an
    attribute now (Enhanced: face). Its other own tags stay only when they differ from its prompt's: an image that
    had them just to hold the enhanced tag follows its prompt's tags again."""
    import time as _t
    rows = c.execute("SELECT DISTINCT profile, target FROM attribute_values WHERE attr = 'tags' AND kind = 'image' AND value LIKE 'enhanced-%'").fetchall()
    for profile, sha in rows:
        own = [r[0] for r in c.execute("SELECT value FROM attribute_values WHERE profile = ? AND attr = 'tags' AND kind = 'image' AND target = ? AND value IS NOT NULL ORDER BY rowid",
                                       (profile, sha))]
        done = [t[len("enhanced-"):] for t in own if str(t).startswith("enhanced-")]
        rest = [t for t in own if not str(t).startswith("enhanced-")]
        if done[-1:] and done[-1]:
            c.execute("INSERT OR IGNORE INTO attribute_values (profile, attr, kind, target, value, at) VALUES (?, 'enhanced', 'image', ?, ?, ?)", (profile, sha, done[-1], _t.time()))
        c.execute("DELETE FROM attribute_values WHERE profile = ? AND attr = 'tags' AND kind = 'image' AND target = ? AND value LIKE 'enhanced-%'", (profile, sha))
        h = c.execute("SELECT prompt_hash FROM images WHERE profile = ? AND sha256 = ?", (profile, sha)).fetchone()
        theirs = [r[0] for r in c.execute("SELECT value FROM attribute_values WHERE profile = ? AND attr = 'tags' AND kind = 'prompt' AND target = ? AND value IS NOT NULL",
                                          (profile, h[0]))] if h and h[0] else []
        if {str(t).lower() for t in rest} == {str(t).lower() for t in theirs}:
            c.execute("DELETE FROM attribute_values WHERE profile = ? AND attr = 'tags' AND kind = 'image' AND target = ?", (profile, sha))
