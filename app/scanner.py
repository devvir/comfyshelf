"""Scan folders recursively and keep the database in step with the files.

Per file:
  known path, same size and mtime  -> nothing to read
  otherwise                        -> sha256 of the content
      sha known at a path that no longer exists -> the file moved: update its path
      sha known at a path that still exists     -> a copy: new row, metadata copied, no parsing
      sha unknown                               -> read the PNG metadata, new row
Rows whose files are gone are marked missing (kept, so a later scan can find them again).
"""
from __future__ import annotations

import os
import re
import time
from pathlib import Path
from typing import Callable

from . import arrival, db, events, hashes, media, quickstart
from . import kinds
from .states import IMG, JOB

Log = Callable[[str], None]


def walk(roots: list[Path], exclude: list[str]) -> list[Path]:
    out, held = [], kinds.endings()  # the files the library holds: pictures, videos, and the kinds extensions add (kinds.py)
    for root in roots:
        if not root.is_dir():
            continue
        for dirpath, dirnames, filenames in os.walk(root):
            # in name order: files are numbered (their ids) the same on every machine, not in the filesystem's own order
            dirnames[:] = sorted(d for d in dirnames if d not in exclude and not d.startswith("."))
            out += [Path(dirpath) / f for f in sorted(filenames) if f.lower().endswith(held)]
    return out


STILL_WRITING_S = 3.0  # a video in the staging folder changed this recently is still being written by the engine: left for the next look


def _job_runs(c, name: str) -> bool:
    """Whether the job that saved this file (its name says which: cs-<node>~<the job's first 8 characters>_...) is
    still running. Its files are its own until it has ended: filed sooner, the engine finds its file gone."""
    m = re.search(r"~([0-9a-f]{8})_\d+_\.", name)
    return bool(m and c.execute(f"SELECT 1 FROM queue WHERE id >= ? AND id < ? AND state = '{JOB.RUNNING}' LIMIT 1", (m.group(1), m.group(1) + "\uffff")).fetchone())


def _one(c, i, p, files, seen, stats, told, space, log, progress, quick) -> None:
    """One file looked at: new, moved, copied, changed or as it was."""
    if progress and (i % 25 == 0 or i == len(files)):
        progress(i, len(files))
    sp = str(p)
    seen.add(sp)
    try:
        st = p.stat()
    except FileNotFoundError:
        return
    if quick and (k := kinds.of(p)) is not None and k.slow and (time.time() - st.st_mtime < STILL_WRITING_S or _job_runs(c, p.name)):
        return  # the engine is still writing it, or may yet: a job can leave its video alone for longer than that and come back to it
    row = c.execute("SELECT id,sha256,size,mtime_ns,missing FROM images WHERE path=?", (sp,)).fetchone()
    if quick and row is None and k is not None and k.slow and quickstart.make(p):  # a video just made: so that it plays from its first bytes
        st = p.stat()
    if row and row["size"] == st.st_size and row["mtime_ns"] == st.st_mtime_ns:
        if row["missing"]:
            c.execute(f"UPDATE images SET missing = {IMG.PRESENT} WHERE id=?", (row["id"],))
        stats["unchanged"] += 1
        return
    try:
        sha = hashes.of_file(p)
    except OSError as e:  # one file that cannot be read: said, and the scan goes on
        log(f"scan: {p} cannot be read ({e.strerror or e})")
        stats["errors"] += 1
        return
    now = time.time()
    if row:  # same path, different content: the file was overwritten
        if row["sha256"] == sha:
            c.execute(f"UPDATE images SET size=?, mtime_ns=?, missing = {IMG.PRESENT}, last_seen=? WHERE id=?", (st.st_size, st.st_mtime_ns, now, row["id"]))
            stats["unchanged"] += 1
            return
        c.execute("DELETE FROM images WHERE id=?", (row["id"],))
        told.add("image.gone", space(p), ids=[row["id"]], how="replaced")  # its file holds another picture now: that one arrives
        stats["changed"] += 1
    same = c.execute("SELECT * FROM images WHERE sha256=? ORDER BY id", (sha,)).fetchall()
    gone = next((r for r in same if r["path"] not in seen and not Path(r["path"]).exists()), None)
    if gone:
        c.execute(f"UPDATE images SET path=?, size=?, mtime_ns=?, missing = {IMG.PRESENT}, last_seen=?, profile=? WHERE id=?",
                  (sp, st.st_size, st.st_mtime_ns, now, space(p), gone["id"]))
        if gone["prompt_hash"]:  # moved into another space, maybe: its prompt is known there, by its text
            db.know_prompts(c, space(p), [gone["prompt_hash"]])
        told.add("image.moved", space(p), ids=[gone["id"]])
        stats["moved"] += 1
    elif same:
        src = dict(same[0])
        for k in ("id",):
            src.pop(k)
        src.update(path=sp, size=st.st_size, mtime_ns=st.st_mtime_ns, missing=IMG.PRESENT, trashed=None, origin=None, first_seen=now, last_seen=now, profile=space(p))
        cols = ",".join(src)
        cur = c.execute(f"INSERT INTO images({cols}) VALUES ({','.join('?' * len(src))})", tuple(src.values()))
        if src.get("prompt_hash"):
            db.know_prompts(c, src["profile"], [src["prompt_hash"]])
        told.add("image.arrived", src["profile"], id=cur.lastrowid, sha=sha, prompt_hash=src.get("prompt_hash"), gen_sig=src.get("gen_sig"))
        stats["copies"] += 1
    else:
        _iid, err = arrival.new_image(c, p, sha, st, space(p), told)
        stats["new"] += 1
        if err:
            stats["errors"] += 1
    if c.in_transaction:  # each file's rows kept at once: the next file is read with the database free
        c.commit()


def scan(roots: list[Path], exclude: list[str], log: Log = print, progress: Callable[[int, int], None] | None = None, quick: bool = False,
         staging_root: Path | None = None) -> dict:
    """quick: no look for files that disappeared (the watch of the staging folder, every second). A full scan
    walks everything under the roots and finds what went missing. staging_root: the folder the staging folder is
    in, when it is not the first root (an output folder elsewhere): a staged file's space is found from it."""
    from . import users
    from .config import STAGING
    c = db.connect()
    t0 = time.time()
    files = walk(roots, exclude)
    slugs = users.slug_map(c)  # the space of a file, from its folder (users.py)
    under = ([staging_root] if staging_root else []) + roots[:1]
    space = lambda p: users.profile_of_path(p, under, slugs, STAGING) if under else users.ROOT_PROFILE
    stats = dict(files=len(files), unchanged=0, new=0, moved=0, copies=0, changed=0, missing=0, errors=0)
    log(f"scan: {len(files)} PNG files under {', '.join(map(str, roots))}")
    seen: set[str] = set()
    told = events.Batch()  # what happened, said once it is committed
    try:
        for i, p in enumerate(files, 1):
            mine = events.Batch()  # this file's news: said only once its rows are kept
            try:
                _one(c, i, p, files, seen, stats, mine, space, log, progress, quick)
                told.held += mine.held
            except Exception as e:  # noqa: BLE001 - one file that cannot be taken is said and left; the others go on
                if c.in_transaction:
                    c.rollback()
                log(f"scan: {p} was left for now ({e!r})")
                stats["errors"] += 1
            if i % 50 == 0:
                told.flush()
    finally:  # what was recorded is said, even when the scan stops early: a page is never left without the news
        told.flush()
    # files that disappeared (only those under the scanned roots)
    root_strs = [str(r).rstrip("/") + "/" for r in roots]
    gone_ids: dict[int, list[int]] = {}
    for r in [] if quick else c.execute(f"SELECT id,path,profile FROM images WHERE missing = {IMG.PRESENT}").fetchall():
        if r["path"] not in seen and any(r["path"].startswith(rs) for rs in root_strs) and not Path(r["path"]).exists():
            c.execute(f"UPDATE images SET missing = {IMG.MISSING} WHERE id=?", (r["id"],))
            gone_ids.setdefault(r["profile"], []).append(r["id"])
            stats["missing"] += 1
            if stats["missing"] % 100 == 0:  # a whole folder gone: in short steps, not one long lock
                c.commit()
    for profile, ids in gone_ids.items():
        told.add("image.gone", profile, ids=ids, how="missing")
    c.commit()
    told.flush()
    if not quick:
        db.tune(c)
        stats["adopted"] = sum(adopt_trash(c, root / ".trash") for root in roots)
        c.execute("DELETE FROM settings WHERE key = 'thumbs_before'")  # the thumbnail backfill walks the library again (what changed outside)
        c.commit()
    stats["seconds"] = round(time.time() - t0, 1)
    log("scan done: " + ", ".join(f"{k}={v}" for k, v in stats.items()))
    return stats


def adopt_trash(c, trash: Path) -> int:
    """Files in the trash folder the database doesn't know (deleted by an earlier version, or put there by hand)
    taken in as trashed images, so the gallery's trash view shows them and can restore them. Their metadata is read
    from the file; when they were deleted is the batch folder's time (its name), else the file's. Duplicates the
    mover set aside stay out."""
    if not trash.is_dir():
        return 0
    known = {r[0] for r in c.execute("SELECT path FROM images WHERE path LIKE ?", (str(trash) + "/%",))}
    now, n = time.time(), 0
    for dirpath, dirnames, filenames in os.walk(trash):
        dirnames[:] = sorted(d for d in dirnames if d != "duplicates")
        for f in sorted(filenames):
            p = Path(dirpath) / f
            if not f.lower().endswith(kinds.endings()) or str(p) in known:
                continue
            try:
                st = p.stat()
                sha = hashes.of_file(p)
            except OSError:  # gone since listed, or not readable: left where it is
                continue
            try:
                when = time.mktime(time.strptime(p.parent.name, "%Y%m%d-%H%M%S")) if p.parent != trash else st.st_mtime
            except ValueError:
                when = st.st_mtime
            meta, graph_json, w, h, err, sig = arrival.parse_file(p)
            vals = db.meta_values(meta)
            vals.update(sha256=sha, size=st.st_size, mtime_ns=st.st_mtime_ns, path=str(p), missing=IMG.TRASHED, trashed=when, width=w, height=h, kind=media.kind(p), duration=media.duration(p),
                        made_at=st.st_mtime, first_seen=now, last_seen=now, parse_error=err, graph_json=graph_json, gen_sig=sig)
            cols = ",".join(vals)
            c.execute(f"INSERT INTO images({cols}) VALUES ({','.join('?' * len(vals))})", tuple(vals.values()))
            db.remember_prompt(c, meta, 0)
            c.commit()
            n += 1
    return n
