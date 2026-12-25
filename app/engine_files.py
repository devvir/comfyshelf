"""Whose the engine's files are. The engine keeps every space's files together (its input folder, its temporary
previews), under names anyone could guess. This says which space put each one there, so a user is shown their
own and no one else's: a file uploaded for the canvas or for Enhance, and what a job's nodes made.

Outputs need no record: a job saves under its space's own folder (jobqueue.in_space)."""
from __future__ import annotations

import sqlite3
import time

TABLE = """CREATE TABLE IF NOT EXISTS engine_files (   -- the engine's files, by the space that put each there (engine_files.py)
  type    TEXT NOT NULL,      -- input | temp | output: the engine's folder
  name    TEXT NOT NULL,      -- its path in that folder (subfolder/name)
  profile INTEGER NOT NULL,
  at      REAL,
  source  TEXT,               -- an input's: a file with the same bytes (its picture in the library, or the artifact a job kept of it), to put it back from (input_folder.py)
  PRIMARY KEY (type, name, profile)
);
"""


def path(filename: str, subfolder: str = "") -> str:
    return f"{subfolder.strip('/')}/{filename}" if subfolder.strip("/") else filename


def record(c: sqlite3.Connection, type: str, names: list[str], profile: int, source: str | None = None) -> None:
    """source: for an input, a file here with the same bytes (its picture in the library): it is put back from there
    when a job needs it again after the input folder was cleaned (input_folder.py)."""
    c.executemany("""INSERT INTO engine_files (type, name, profile, at, source) VALUES (?, ?, ?, ?, ?)
                     ON CONFLICT (type, name, profile) DO UPDATE SET at = excluded.at, source = COALESCE(excluded.source, source)""",
                  [(type, n, profile, time.time(), source) for n in names])


def record_outputs(c: sqlite3.Connection, outputs: dict, profile: int) -> None:
    """What a job's nodes made, as the engine names them ({node: {images: [{filename, subfolder, type}]}})."""
    for kind, names in of_outputs(outputs).items():
        record(c, kind, sorted(names), profile)


def of_outputs(outputs: dict) -> dict[str, set[str]]:
    found: dict[str, set[str]] = {}
    for out in (outputs or {}).values():
        for files in (out or {}).values() if isinstance(out, dict) else []:
            for f in files if isinstance(files, list) else []:
                if isinstance(f, dict) and f.get("filename"):
                    found.setdefault(str(f.get("type") or "output"), set()).add(path(str(f["filename"]), str(f.get("subfolder") or "")))
    return found


def owns(c: sqlite3.Connection, type: str, name: str, profile: int) -> bool:
    return c.execute("SELECT 1 FROM engine_files WHERE type = ? AND name = ? AND profile = ?", (type, name, profile)).fetchone() is not None


def owned(c: sqlite3.Connection, type: str, profile: int) -> set[str]:
    return {r[0] for r in c.execute("SELECT name FROM engine_files WHERE type = ? AND profile = ?", (type, profile))}
