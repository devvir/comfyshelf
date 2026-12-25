"""The trash. A deleted image's file moves to <first scan folder>/.trash/<time>/ (the scanner skips hidden folders)
and its row stays, in the trash (IMG.TRASHED): the gallery's Trash view, where it is restored or deleted for good.
Every function works on one space's images, and says what it did once it is saved (image.gone, image.restored), so
what is kept about a destroyed image goes with it (listeners/purge.py)."""
from __future__ import annotations

import os
import shutil
import sqlite3
import time
from pathlib import Path

from . import db, events, labels
from .config import Settings
from .states import IMG


def folder(settings: Settings) -> Path:
    return settings.scan_dirs[0] / ".trash"


def _move(src: Path, dst: Path) -> None:
    try:
        os.rename(src, dst)
    except OSError:  # another disk
        shutil.move(str(src), str(dst))


def _turn(c: sqlite3.Connection, src: Path, to: Path) -> None:
    """The turn to write, taken before a file is moved: a library too busy to write leaves the file where it is. Not
    for a file that goes to another disk: it is copied, and nobody else could write meanwhile."""
    if src.stat().st_dev == to.stat().st_dev:
        db.begin(c)


def delete(c: sqlite3.Connection, settings: Settings, profile: int, shown: list[tuple[int, str]]) -> dict:
    """Images to the trash. shown: (id, the content version the page showed). Only what the page showed: a file
    whose content isn't that version is left alone. An image waiting in the queue is not one to delete (its job is
    cancelled instead), and one in the trash already stays as it is. {trashed, already_gone, changed, read_only, trash}"""
    settings.need_output()  # a file on a drive that is away is not gone
    from . import hashes
    batch = folder(settings) / time.strftime("%Y%m%d-%H%M%S")
    moved, gone, changed, kept = 0, 0, 0, 0
    now, trashed, deleted = time.time(), [], []
    for iid, v in shown:
        r = c.execute(f"SELECT path, sha256, missing FROM images WHERE id=? AND missing != {IMG.QUEUED} AND profile = ?", (iid, profile)).fetchone()
        if r and r["missing"] == IMG.TRASHED:  # there already
            continue
        if not r or not v or not r["sha256"].startswith(v):
            changed += 1
            continue
        src = Path(r["path"])
        if any(src.is_relative_to(d) for d in settings.read_only):  # images from before: never changed here
            kept += 1
            continue
        if not src.exists():
            gone += 1
            deleted.append(iid)
            c.execute("DELETE FROM images WHERE id=?", (iid,))
            continue
        if not hashes.of_file(src).startswith(v):  # overwritten since the last scan
            changed += 1
            continue
        batch.mkdir(parents=True, exist_ok=True)
        _turn(c, src, batch)
        dst, n = batch / src.name, 1
        while dst.exists():
            dst, n = batch / f"{src.stem}~{n}{src.suffix}", n + 1
        _move(src, dst)
        c.execute(f"UPDATE images SET path=?, origin=?, missing = {IMG.TRASHED}, trashed=? WHERE id=?", (str(dst), str(src), now, iid))
        c.commit()  # file by file: where each file is, is always what the database says
        trashed.append(iid)
        moved += 1
    c.commit()
    for ids, how in ((trashed, "trashed"), (deleted, "deleted")):
        if ids:
            events.emit("image.gone", profile, ids=ids, how=how)
    return {"trashed": moved, "already_gone": gone, "changed": changed, "read_only": kept, "trash": batch}


def _trashed(c: sqlite3.Connection, profile: int, ids: list[int] | None) -> list:
    """A space's trashed images: these, or all of them (ids None)."""
    q = f"SELECT id, path, origin, sha256, job FROM images WHERE missing = {IMG.TRASHED} AND profile = ?"
    if ids is None:
        return c.execute(q, (profile,)).fetchall()
    return c.execute(f"{q} AND id IN ({','.join('?' * len(ids))})", (profile, *ids)).fetchall() if ids else []


def restore(c: sqlite3.Connection, settings: Settings, profile: int, ids: list[int] | None) -> dict:
    """Trashed images back (ids None: all): each file to where it was (or to the staging folder, to be filed again,
    when that place is taken), and the image back in the gallery. {restored, gone}"""
    settings.need_output()  # a file on a drive that is away is not gone
    restored, gone, back, lost, jobs = 0, 0, [], [], []
    for r in _trashed(c, profile, ids):
        src = Path(r["path"])
        if not src.exists():
            gone += 1
            lost.append(r["id"])
            jobs.append(r["job"])
            c.execute("DELETE FROM images WHERE id=?", (r["id"],))
            continue
        dst = Path(r["origin"]) if r["origin"] and not Path(r["origin"]).exists() else settings.staging_dir / src.name
        dst.parent.mkdir(parents=True, exist_ok=True)
        _turn(c, src, dst.parent)
        while dst.exists():
            dst = dst.with_name(f"{dst.stem}~{dst.suffix}")
        _move(src, dst)
        c.execute(f"UPDATE images SET path=?, origin=NULL, missing = {IMG.PRESENT}, trashed=NULL WHERE id=?", (str(dst), r["id"]))
        c.commit()
        back.append(r["id"])
        restored += 1
    c.commit()
    if back:
        events.emit("image.restored", profile, ids=back)
    if lost:
        events.emit("image.gone", profile, ids=lost, how="deleted", jobs=[j for j in jobs if j])
    _tidy(folder(settings))
    return {"restored": restored, "gone": gone}


def destroy(c: sqlite3.Connection, settings: Settings, profile: int, ids: list[int] | None) -> dict:
    """Trashed images deleted for good (ids None: all): the files removed, the images forgotten, and with them a
    prompt nothing is left of. {destroyed, unused_collections: the collections they were in that nothing uses now}"""
    settings.need_output()  # a file on a drive that is away is not gone
    n, done, shas, jobs = 0, [], [], []
    doomed = _trashed(c, profile, ids)
    had, prompts = set(), set()  # the collections they were in, and their prompts
    for i in range(0, len(doomed), 500):
        part = [d["id"] for d in doomed[i:i + 500]]
        for r in c.execute(f"SELECT DISTINCT {labels.EFF_COLL}, prompt_hash FROM images WHERE id IN ({','.join('?' * len(part))})", part):
            had.add(r[0])
            prompts.add(r[1])
    for r in doomed:
        Path(r["path"]).unlink(missing_ok=True)
        c.execute("DELETE FROM images WHERE id=?", (r["id"],))
        c.commit()  # file by file: a failure halfway leaves no file gone with its image still listed
        done.append(r["id"])
        shas.append(r["sha256"])
        jobs.append(r["job"])
        n += 1
    if done:
        events.emit("image.gone", profile, ids=done, shas=shas, how="deleted", jobs=[j for j in jobs if j])
    _tidy(folder(settings))
    labels.forget_prompts(c, profile, prompts)
    return {"destroyed": n, "unused_collections": labels.unused(c, profile, had)}


def _tidy(trash: Path) -> None:
    """The trash's empty batch folders removed."""
    if not trash.is_dir():
        return
    for d in sorted(trash.iterdir(), reverse=True):
        if d.is_dir() and not any(d.iterdir()):
            d.rmdir()
