"""Move images into the sorted tree, using what the last scan stored (run a scan first).

Every move updates the image's path in the database in the same step and is logged in the
"moves" table. Files the database thinks exist but don't are marked missing and skipped.
Renaming a prompt alias, model alias or LoRA alias and running the mover again moves the
affected folders' files to their new place.
"""
from __future__ import annotations

import os
import shutil
import time
import uuid
from pathlib import Path
from typing import Callable

from . import db, naming

Log = Callable[[str], None]


def plan(sorted_dir: Path, roots: list[Path], min_age: int) -> list[dict]:
    c = db.connect()
    al, pal = db.aliases(c), db.prompt_aliases(c)
    root_strs = [str(r).rstrip("/") + "/" for r in roots]
    now = time.time()
    taken: set[str] = set()
    out = []
    rows = c.execute("SELECT * FROM images WHERE has_meta=1 AND missing=0 ORDER BY made_at, id").fetchall()
    for r in rows:
        src = Path(r["path"])
        if not any(r["path"].startswith(rs) for rs in root_strs):
            continue
        if now - (r["made_at"] or 0) < min_age:
            continue
        tdir = naming.target_dir(r, sorted_dir, al, pal)
        base = naming.base_name(r)
        if src.parent == tdir and naming.is_named(src, base):
            continue
        dst = naming.next_free(tdir, base, src.suffix.lower(), taken)
        taken.add(str(dst))
        out.append({"id": r["id"], "src": str(src), "dst": str(dst)})
    return out


def _cleanup_empty(sorted_dir: Path) -> int:
    removed = 0
    if not sorted_dir.is_dir():
        return 0
    for dirpath, dirnames, filenames in os.walk(sorted_dir, topdown=False):
        p = Path(dirpath)
        if p != sorted_dir and not any(p.iterdir()):
            p.rmdir()
            removed += 1
    return removed


def move(sorted_dir: Path, roots: list[Path], min_age: int, dry_run: bool = False, log: Log = print,
         progress: Callable[[int, int], None] | None = None) -> dict:
    c = db.connect()
    todo = plan(sorted_dir, roots, min_age)
    stats = dict(planned=len(todo), moved=0, missing=0, failed=0, dry_run=dry_run)
    if dry_run:
        for m in todo[:200]:
            log(f"would move  {m['src']}\n         ->  {m['dst']}")
        if len(todo) > 200:
            log(f"... and {len(todo) - 200} more")
        log(f"dry run: {len(todo)} files would move")
        stats["plan"] = todo
        return stats
    batch = time.strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:6]
    for i, m in enumerate(todo, 1):
        if progress:
            progress(i, len(todo))
        src, dst = Path(m["src"]), Path(m["dst"])
        if not src.exists():
            c.execute("UPDATE images SET missing=1 WHERE id=?", (m["id"],))
            c.commit()
            stats["missing"] += 1
            continue
        try:
            dst.parent.mkdir(parents=True, exist_ok=True)
            if dst.exists():  # appeared since planning
                dst = naming.next_free(dst.parent, dst.name.rsplit("_", 1)[0], dst.suffix, set())
            try:
                os.rename(src, dst)
            except OSError:
                shutil.move(str(src), str(dst))  # across filesystems
            st = dst.stat()
            c.execute("UPDATE images SET path=?, mtime_ns=?, last_seen=? WHERE id=?", (str(dst), st.st_mtime_ns, time.time(), m["id"]))
            c.execute("INSERT INTO moves(image_id,src,dst,at,batch) VALUES (?,?,?,?,?)", (m["id"], str(src), str(dst), time.time(), batch))
            c.commit()
            stats["moved"] += 1
        except Exception as e:
            c.rollback()
            stats["failed"] += 1
            log(f"FAILED {src}: {e}")
    stats["empty_dirs_removed"] = _cleanup_empty(sorted_dir)
    stats["batch"] = batch
    log("move done: " + ", ".join(f"{k}={v}" for k, v in stats.items() if k != "plan"))
    return stats


def undo(batch: str, log: Log = print) -> dict:
    """Put the files of one move batch back where they came from (newest first)."""
    c = db.connect()
    rows = c.execute("SELECT * FROM moves WHERE batch=? ORDER BY id DESC", (batch,)).fetchall()
    back = 0
    for r in rows:
        src, dst = Path(r["dst"]), Path(r["src"])
        if not src.exists() or dst.exists():
            log(f"skip {src}")
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        os.rename(src, dst)
        c.execute("UPDATE images SET path=? WHERE id=?", (str(dst), r["image_id"]))
        c.commit()
        back += 1
    log(f"undo {batch}: {back} of {len(rows)} files put back")
    return {"restored": back, "total": len(rows)}
