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

import hashlib
import json
import os
import time
from pathlib import Path
from typing import Callable

from . import comfymeta, db, events, labels, placeholders, thumbs, workflow
from .attributes import creation
from .states import IMG

IMAGE_EXT = (".png",)
Log = Callable[[str], None]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def walk(roots: list[Path], exclude: list[str]) -> list[Path]:
    out = []
    for root in roots:
        if not root.is_dir():
            continue
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = [d for d in dirnames if d not in exclude and not d.startswith(".")]
            out += [Path(dirpath) / f for f in filenames if f.lower().endswith(IMAGE_EXT)]
    return out


def parse_file(path: Path) -> tuple[dict | None, str | None, int | None, int | None, str | None, str | None]:
    """(meta, graph_json, width, height, error, generation signature)."""
    try:
        graph, _workflow, w, h = comfymeta.read_png(path)
    except Exception as e:  # unreadable or not really a PNG
        return None, None, None, None, f"unreadable: {e}", None
    if graph is None:
        return None, None, w, h, "no ComfyUI metadata", None
    sig = workflow.signature(graph)
    try:
        return comfymeta.parse_graph(graph), json.dumps(graph), w, h, None, sig
    except comfymeta.ParseError as e:
        return None, json.dumps(graph), w, h, str(e), sig
    except Exception as e:  # odd graphs should never stop a scan
        return None, json.dumps(graph), w, h, f"parser error: {e!r}", sig


def scan(roots: list[Path], exclude: list[str], log: Log = print, progress: Callable[[int, int], None] | None = None, quick: bool = False,
         thumb_dir: Path | None = None) -> dict:
    """quick: no look for files that disappeared (the watch of the staging folder, every second). A full scan
    walks everything under the roots and finds what went missing."""
    from . import users
    from .config import STAGING
    c = db.connect()
    t0 = time.time()
    files = walk(roots, exclude)
    slugs = users.slug_map(c)  # the space of a file, from its folder (users.py)
    space = lambda p: users.profile_of_path(p, roots[0], slugs, STAGING) if roots else users.ROOT_PROFILE
    stats = dict(files=len(files), unchanged=0, new=0, moved=0, copies=0, changed=0, missing=0, errors=0)
    log(f"scan: {len(files)} PNG files under {', '.join(map(str, roots))}")
    seen: set[str] = set()
    told = events.Batch()  # what happened, said once it is committed
    for i, p in enumerate(files, 1):
        if progress and (i % 25 == 0 or i == len(files)):
            progress(i, len(files))
        sp = str(p)
        seen.add(sp)
        try:
            st = p.stat()
        except FileNotFoundError:
            continue
        row = c.execute("SELECT id,sha256,size,mtime_ns,missing FROM images WHERE path=?", (sp,)).fetchone()
        if row and row["size"] == st.st_size and row["mtime_ns"] == st.st_mtime_ns:
            if row["missing"]:
                c.execute(f"UPDATE images SET missing = {IMG.PRESENT} WHERE id=?", (row["id"],))
            stats["unchanged"] += 1
            continue
        try:
            sha = sha256_file(p)
        except OSError as e:  # one file that cannot be read: said, and the scan goes on
            log(f"scan: {p} cannot be read ({e.strerror or e})")
            stats["errors"] += 1
            continue
        now = time.time()
        if row:  # same path, different content: the file was overwritten
            if row["sha256"] == sha:
                c.execute(f"UPDATE images SET size=?, mtime_ns=?, missing = {IMG.PRESENT}, last_seen=? WHERE id=?", (st.st_size, st.st_mtime_ns, now, row["id"]))
                stats["unchanged"] += 1
                continue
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
            # the slow part (reading the file, its thumbnail) first, with nothing written yet: the database is
            # locked only for the few rows below, so the queue, ratings and labels never wait on a scan
            meta, graph_json, w, h, err, sig = parse_file(p)
            if thumb_dir:
                try:
                    thumbs.make(thumb_dir, p, sha)
                except Exception:  # a broken file: the page shows what it can
                    pass
            vals = db.meta_values(meta)
            vals.update(sha256=sha, size=st.st_size, mtime_ns=st.st_mtime_ns, path=sp, missing=IMG.PRESENT, width=w, height=h,
                        made_at=st.st_mtime, first_seen=now, last_seen=now, parse_error=err, graph_json=graph_json, gen_sig=sig, profile=space(p))
            iid = placeholders.arrived(c, sig, vals["profile"], vals)  # its job's queued row, which becomes it
            if iid is None:
                cols = ",".join(vals)
                iid = c.execute(f"INSERT INTO images({cols}) VALUES ({','.join('?' * len(vals))})", tuple(vals.values())).lastrowid
            told.add("image.arrived", vals["profile"], id=iid, sha=sha, prompt_hash=vals.get("prompt_hash"), gen_sig=sig)
            db.remember_prompt(c, meta, vals["profile"])
            found, now_given = labels.given_now(c, p, sig, vals["profile"])  # the job as it is now, else the file
            creation.arrived(c, sha, vals.get("prompt_hash"), sig, vals["profile"], now_given if found else labels.sent_with(p))
            creation.computed(c, sha, vals.get("prompt_hash"), vals["profile"], {**vals, "meta": meta})
            stats["new"] += 1
            if err:
                stats["errors"] += 1
        if c.in_transaction:  # each file's rows kept at once: the next file is read with the database free
            c.commit()
        if i % 50 == 0:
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
        dirnames[:] = [d for d in dirnames if d != "duplicates"]
        for f in filenames:
            p = Path(dirpath) / f
            if not f.lower().endswith(IMAGE_EXT) or str(p) in known:
                continue
            try:
                st = p.stat()
                sha = sha256_file(p)
            except OSError:  # gone since listed, or not readable: left where it is
                continue
            try:
                when = time.mktime(time.strptime(p.parent.name, "%Y%m%d-%H%M%S")) if p.parent != trash else st.st_mtime
            except ValueError:
                when = st.st_mtime
            meta, graph_json, w, h, err, sig = parse_file(p)
            vals = db.meta_values(meta)
            vals.update(sha256=sha, size=st.st_size, mtime_ns=st.st_mtime_ns, path=str(p), missing=IMG.TRASHED, trashed=when, width=w, height=h,
                        made_at=st.st_mtime, first_seen=now, last_seen=now, parse_error=err, graph_json=graph_json, gen_sig=sig)
            cols = ",".join(vals)
            c.execute(f"INSERT INTO images({cols}) VALUES ({','.join('?' * len(vals))})", tuple(vals.values()))
            db.remember_prompt(c, meta, 0)
            c.commit()
            n += 1
    return n
