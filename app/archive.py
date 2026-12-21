"""The model archive: model files moved off the models folder to a folder elsewhere (another drive), and back when
wanted. Optional: root sets the folder in Settings (./shelf archive, through the builder), and nothing is archived
without one.

The archive holds the same tree as the models folder (diffusion_models/Wan/x.safetensors in both). A file restored
keeps its copy in the archive, so archiving it again only removes it from the models folder.

The folder has a marker (.comfyshelf-archive) whose id ./shelf keeps in .env (ARCHIVE_ID). The archive is reachable
only where that marker is: a drive that is not mounted leaves an empty folder, which is never filled.

Moves are asked for (Tools > Models, a missing model a job needs, the size limit) and done one at a time by the
worker (background/archive.py), never inside a request. A move that finds the archive unreachable waits for it;
root is told once per outage. model_archive lists what the archive holds, so an archived model is known while the
archive cannot be read."""
from __future__ import annotations

import logging
import os
import shutil
import time
from pathlib import Path

from . import events  # (db reads TABLES from here: it is imported where used)

log = logging.getLogger("comfyshelf.archive")

MARKER = ".comfyshelf-archive"
MOUNT = Path("/archive")  # where the API sees the archive's drive (docker-compose.yml)
ARCHIVE, RESTORE = "archive", "restore"
CHUNK = 16 << 20

TABLES = """
CREATE TABLE IF NOT EXISTS model_archive (
  rel         TEXT PRIMARY KEY,          -- the file under the models folder, and under the archive (diffusion_models/Wan/x.safetensors)
  size        INTEGER NOT NULL,
  archived_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS model_moves (
  rel      TEXT PRIMARY KEY,             -- a model file to move (as above)
  action   TEXT NOT NULL,                -- archive | restore
  why      TEXT NOT NULL,                -- you | limit | job: who asked
  asked_at REAL NOT NULL,
  error    TEXT                          -- why it was not done (it stays listed until asked again or dismissed)
);
"""

_told_unreachable = False  # root was told the archive cannot be reached: once, until it can again
progress: dict = {}         # the move under way: rel, action, done, total (bytes)


def configured() -> bool:
    return bool(os.environ.get("ARCHIVE_ID"))


def folder() -> str:
    """The archive's folder as the host names it (shown to the user)."""
    return os.environ.get("ARCHIVE_DIR", "")


def root() -> Path:
    sub = os.environ.get("ARCHIVE_SUB", "")
    return MOUNT / sub if sub else MOUNT


def reachable() -> bool:
    """The archive's drive is there: its marker is, with the id ./shelf wrote."""
    if not configured():
        return False
    try:
        return (root() / MARKER).read_text().strip() == os.environ["ARCHIVE_ID"]
    except OSError:
        return False


def models_dir() -> Path | None:
    from . import context
    return context.comfy_client.models_dir if context.comfy_client else None


def safe(rel: str) -> bool:
    p = Path(rel)
    return bool(rel) and not p.is_absolute() and ".." not in p.parts and len(p.parts) >= 2


# ---------------------------------------------------------------- asking (a put: the worker does the moving)
def ask(c, rels: list[str], action: str, why: str = "you") -> int:
    """Moves asked for: listed for the worker, woken. Returns how many were listed."""
    rels = [r for r in dict.fromkeys(rels) if safe(r)]
    now = time.time()
    c.executemany("INSERT INTO model_moves (rel, action, why, asked_at, error) VALUES (?,?,?,?,NULL) "
                  "ON CONFLICT(rel) DO UPDATE SET action = excluded.action, why = excluded.why, asked_at = excluded.asked_at, error = NULL",
                  [(r, action, why, now) for r in rels])
    c.commit()
    _wake()
    events.emit("archive.changed", None)
    return len(rels)


def dismiss(c, rels: list[str]) -> None:
    c.executemany("DELETE FROM model_moves WHERE rel = ?", [(r,) for r in rels])
    c.commit()
    events.emit("archive.changed", None)


def _wake() -> None:
    try:
        from .background.archive import worker
        worker.wake()
    except Exception:  # noqa: BLE001 - no worker (a test, the command line): the moves wait for it
        pass


def archived(c) -> dict[str, dict]:
    """What the archive holds: {rel: {size, archived_at}}."""
    return {r["rel"]: {"size": r["size"], "archived_at": r["archived_at"]} for r in c.execute("SELECT rel, size, archived_at FROM model_archive")}


def find(c, name: str) -> str | None:
    """An archived file by the name a workflow gives it (with or without its folders): its rel, or None."""
    want = name.replace("\\", "/").rsplit("/", 1)[-1]
    for (rel,) in c.execute("SELECT rel FROM model_archive WHERE rel = ? OR rel LIKE ?", (name, f"%/{want}")):
        if rel.rsplit("/", 1)[-1] == want:
            return rel
    return None


# ---------------------------------------------------------------- the worker's round
def work() -> None:
    """One round: the archive's state noted, then each move asked for, one at a time."""
    global _told_unreachable
    from . import db
    c = db.connect()
    if not configured():
        return
    if not reachable():
        waiting = c.execute("SELECT COUNT(*) FROM model_moves WHERE error IS NULL").fetchone()[0]
        if waiting and not _told_unreachable:
            _told_unreachable = True
            _tell(c, "The model archive cannot be reached",
                  f"The model archive at {folder()} cannot be reached. {waiting} model{'s' if waiting != 1 else ''} will be moved when it can.")
            events.emit("archive.changed", None)
        return
    if _told_unreachable:
        _told_unreachable = False
        events.emit("archive.changed", None)
    _reconcile(c)
    for r in c.execute("SELECT rel, action FROM model_moves WHERE error IS NULL ORDER BY asked_at").fetchall():
        if not reachable():  # the drive went away during the round: the rest wait
            return
        try:
            (_archive if r["action"] == ARCHIVE else _restore)(c, r["rel"])
            c.execute("DELETE FROM model_moves WHERE rel = ?", (r["rel"],))
        except MoveError as e:
            c.execute("UPDATE model_moves SET error = ? WHERE rel = ?", (str(e), r["rel"]))
        except OSError as e:
            c.execute("UPDATE model_moves SET error = ? WHERE rel = ?", (f"The file could not be moved: {e.strerror or e}.", r["rel"]))
        finally:
            progress.clear()
            c.commit()
            events.emit("archive.changed", None)


_reconciled = 0.0


def _reconcile(c) -> None:
    """The archive's list made to match the folder (files put there by hand, or removed): at most every ten minutes."""
    global _reconciled
    if time.time() - _reconciled < 600:
        return
    _reconciled = time.time()
    from .model_folders import MODEL
    base, have = root(), {}
    for p in base.rglob("*"):
        if p.is_file() and p.suffix.lower() in MODEL and not p.name.endswith(".part"):
            have[p.relative_to(base).as_posix()] = p.stat().st_size
    listed = archived(c)
    now = time.time()
    c.executemany("INSERT OR REPLACE INTO model_archive (rel, size, archived_at) VALUES (?,?,?)",
                  [(r, s, listed.get(r, {}).get("archived_at", now)) for r, s in have.items()])
    c.executemany("DELETE FROM model_archive WHERE rel = ?", [(r,) for r in listed if r not in have])
    c.commit()


class MoveError(Exception):
    """A move that cannot be done, said for the user."""


def _companions(p: Path) -> list[Path]:
    """What goes with a model file: its preview and info files (x.preview.png, x.civitai.info, x.json)."""
    stem = p.name.rsplit(".", 1)[0]
    return [q for q in p.parent.glob(f"{stem}.*") if q != p and q.is_file()] if p.parent.is_dir() else []


def _copy(src: Path, dst: Path, rel: str, action: str) -> None:
    """src copied to dst through dst.part: complete and on disk before it has its name."""
    size = src.stat().st_size
    near = dst.parent
    while not near.exists():  # the nearest folder there is: the same disk
        near = near.parent
    free = shutil.disk_usage(near).free
    if free < size + (1 << 30):
        raise MoveError(f"There is not enough space: {_gb(free)} free, and {rel.rsplit('/', 1)[-1]} needs {_gb(size)}.")
    dst.parent.mkdir(parents=True, exist_ok=True)
    part = dst.with_name(dst.name + ".part")
    progress.update(rel=rel, action=action, done=0, total=size)
    last = 0.0
    with open(src, "rb") as fi, open(part, "wb") as fo:
        while chunk := fi.read(CHUNK):
            fo.write(chunk)
            progress["done"] += len(chunk)
            if time.time() - last > 1:
                last = time.time()
                events.emit("archive.changed", None, progress=dict(progress))
        fo.flush()
        os.fsync(fo.fileno())
    if part.stat().st_size != size:
        part.unlink(missing_ok=True)
        raise MoveError(f"The copy of {rel.rsplit('/', 1)[-1]} is incomplete. It will be tried again.")
    os.replace(part, dst)
    for q in _companions(src):
        if not (dst.parent / q.name).exists():
            shutil.copy2(q, dst.parent / q.name)


def _archive(c, rel: str) -> None:
    from .model_folders import same_file
    base = models_dir()
    if base is None:
        raise MoveError("ComfyShelf cannot reach the models folder.")
    src, dst = base / rel, root() / rel
    if not src.is_file():
        if dst.is_file():
            _listed(c, rel, dst)
            return
        raise MoveError("This file is no longer in the models folder.")
    if src.is_symlink():
        raise MoveError("This file is a link to a file elsewhere. ComfyShelf archives only its own files.")
    n = _in_queue(c, rel)
    if n:
        raise MoveError(f"{n} queued job{'s' if n != 1 else ''} use{'s' if n == 1 else ''} this model. It will be archived when asked again.")
    if dst.is_file():
        if not same_file(src, dst):
            raise MoveError("The archive has a different file of the same name. Rename one of the two files.")
    else:
        _copy(src, dst, rel, ARCHIVE)
    _listed(c, rel, dst)
    for q in [src, *_companions(src)]:
        q.unlink(missing_ok=True)
    _forget_lists()
    log.info("archived %s", rel)


def _restore(c, rel: str) -> None:
    base = models_dir()
    if base is None:
        raise MoveError("ComfyShelf cannot reach the models folder.")
    src, dst = root() / rel, base / rel
    if dst.is_file():
        return
    if not src.is_file():
        c.execute("DELETE FROM model_archive WHERE rel = ?", (rel,))
        raise MoveError("The archive no longer has this file.")
    _copy(src, dst, rel, RESTORE)
    _forget_lists()
    log.info("restored %s", rel)


def _listed(c, rel: str, p: Path) -> None:
    c.execute("INSERT OR REPLACE INTO model_archive (rel, size, archived_at) VALUES (?,?,?)", (rel, p.stat().st_size, time.time()))


def _in_queue(c, rel: str) -> int:
    """How many waiting or running jobs load this file, by the name a workflow gives it (with or without folders)."""
    from .routes.models import _in_queue as by_name
    name = rel.split("/", 1)[1] if "/" in rel else rel  # without its kind's folder: as the engine lists it
    return max(by_name(c, name), by_name(c, name.rsplit("/", 1)[-1]))


def _forget_lists() -> None:
    """The engines list their models again: a file came or went."""
    from . import context, engines
    for e in [*(engines.machine.all if engines.machine else []), *(engines.machine.side if engines.machine else [])]:
        e.client.drop()
    if context.comfy_client:
        context.comfy_client.drop()


def _tell(c, title: str, body: str) -> None:
    from . import notify
    roots = [r[0] for r in c.execute("SELECT id FROM users WHERE role = 'root' AND disabled = 0")]
    notify.notify(c, roots, "archive_problem", title, body, "/?tool=models", tag="archive")


def _gb(n: int) -> str:
    return f"{n / 1e9:.1f} GB"


def state(c) -> dict:
    """What the page shows of the archive."""
    moves = [dict(r) for r in c.execute("SELECT rel, action, why, asked_at, error FROM model_moves ORDER BY asked_at")]
    return {"configured": configured(), "folder": folder(), "reachable": reachable(), "moves": moves,
            "progress": dict(progress) or None}
