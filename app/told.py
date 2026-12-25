"""What each model file says it is, read once and kept until the file changes (signatures.py tells it from the file's
header). A background worker reads the files that are new; a file that just arrived is read before it is put in its
family's folder. Nobody waits for a disk to know what a model is: traits read the table."""
from __future__ import annotations

import logging
import os
import sqlite3
from pathlib import Path

from . import events, folders, media, model_header, signatures

log = logging.getLogger("comfyshelf.models")
KINDS = ("checkpoints", "diffusion_models", "unet", "loras")  # the kinds of model that have a family


def look(c: sqlite3.Connection, root: Path, rel: str) -> bool:
    """Read one file, unless it is as it was when last read, and keep what it says. Whether that changed."""
    try:
        st = (root / rel).stat()
    except OSError:
        return False
    if rel.partition("/")[0] not in KINDS:
        return False
    was = c.execute("SELECT size, mtime, rules, family, starts FROM model_told WHERE path = ?", (rel,)).fetchone()
    if was and tuple(was)[:3] == (st.st_size, st.st_mtime, signatures.VERSION):
        return False
    t = signatures.tell(model_header.read(root / rel))
    new = (t.family, t.starts) if t else (None, None)
    c.execute("INSERT OR REPLACE INTO model_told(path, size, mtime, rules, family, starts) VALUES (?,?,?,?,?,?)",
              (rel, st.st_size, st.st_mtime, signatures.VERSION, *new))
    c.commit()  # at once: whoever asked may go on to move a file of gigabytes, or end without a word
    return new != (tuple(was)[3:] if was else (None, None))


def files(root: Path) -> list[str]:
    """The models with a family in a main folder, linked ones too, by their path in it."""
    out = []
    for kind in KINDS:
        for at, _dirs, names in os.walk(root / kind, followlinks=True):
            out += [(Path(at) / n).relative_to(root).as_posix() for n in names if os.path.splitext(n)[1].lower() in media.MODEL_EXT]
    return out


def sweep(c: sqlite3.Connection) -> int:
    """Read every file that is new or changed: how many say something else than before. A file that is gone keeps its
    line: it may be in the archive, or its drive not there."""
    n = 0
    for f in folders.mains():
        if f.path is None or not f.reachable():
            continue
        for rel in files(f.path):
            n += look(c, f.path, rel)
    if n:
        log.info("read what %s model files are", n)
        events.emit("models.told")
    return n


def known(c: sqlite3.Connection) -> dict[str, tuple[str, str | None]]:
    """A file as the engine names it (without its kind's folder) -> (family, what a video model starts from)."""
    rows = c.execute("SELECT path, family, starts FROM model_told WHERE family IS NOT NULL ORDER BY path LIKE 'loras/%' DESC")
    return {r["path"].partition("/")[2]: (r["family"], r["starts"]) for r in rows}
