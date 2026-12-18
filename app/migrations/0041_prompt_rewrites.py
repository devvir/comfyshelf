from __future__ import annotations

import sqlite3


def up(c: sqlite3.Connection) -> None:
    """The prompt helper's rewrites (app/prompting): each one asked for, what the language model answered, and the
    prompt finally used, which later rewrites learn from."""
    c.execute("""CREATE TABLE IF NOT EXISTS prompt_rewrites (
      id        INTEGER PRIMARY KEY AUTOINCREMENT,
      profile   INTEGER NOT NULL DEFAULT 0,
      style     TEXT NOT NULL,
      source    TEXT NOT NULL,
      examples  INTEGER NOT NULL DEFAULT 0,
      job       TEXT,
      state     TEXT NOT NULL DEFAULT 'waiting',
      result    TEXT,
      final     TEXT,
      error     TEXT,
      at        REAL
    )""")
    c.execute("CREATE INDEX IF NOT EXISTS ix_rewrites_style ON prompt_rewrites(profile, style, id)")
    c.execute("CREATE INDEX IF NOT EXISTS ix_rewrites_job ON prompt_rewrites(job)")
