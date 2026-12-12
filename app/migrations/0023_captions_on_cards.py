from __future__ import annotations

import json
import sqlite3


def up(c: sqlite3.Connection) -> None:
    """What a card's caption has always shown (prompt, model, LoRA, seed, steps, CFG, sampler, scheduler) became a
    choice per user. A user who arranged their attributes before has them stored as not on cards, when that was
    no choice at all: they are on, as the cards have shown them."""
    if not c.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'attribute_show'").fetchone():
        return
    for user, attr, show in c.execute("SELECT user, attr, show FROM attribute_show WHERE attr IN ('prompt','model','lora','seed','steps','cfg','sampler','scheduler')").fetchall():
        try:
            s = json.loads(show)
        except ValueError:
            continue
        if isinstance(s, dict) and "card" in s:
            c.execute("UPDATE attribute_show SET show = ? WHERE user = ? AND attr = ?", (json.dumps({**s, "card": True}), user, attr))
