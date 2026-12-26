"""Put images in their place: output/<kind>/<collection>/<hash>.<ext> (naming.place), using what the last scan stored.
Their collection is their own, else their prompt's (labels.py), else "default".

Only images not filed yet are looked at (new ones: wherever the engine wrote them, or brought in), and those whose
collection just changed (by id: labels.py's callers). A file whose content is there already (the same hash) goes to
the trash: one copy of each image.

Every move updates the image's path in the database in the same step and is logged in the "moves" table (undo puts
a batch back). Files the database thinks exist but don't are marked missing and skipped."""
from __future__ import annotations

import os
import shutil
import time
import uuid
from pathlib import Path
from typing import Callable

from . import db, labels, naming
from .config import STAGING
from .states import IMG

Log = Callable[[str], None]


def _free(folder: Path, sha: str, ext: str, taken: set[str]) -> tuple[Path, bool]:
    """(where it goes, whether that file is this very content already: a duplicate)."""
    n = 1
    while True:
        dst = folder / naming.file_name(sha, ext, n)
        if str(dst) not in taken and not dst.exists():
            return dst, False
        if dst.exists() and str(dst) not in taken:
            from . import hashes
            if hashes.of_file(dst) == sha:
                return dst, True
        n += 1


def plan(sorted_dir: Path, roots: list[Path], min_age: int, ids: list[int] | None = None) -> list[dict]:
    """What to move: these images (ids), or those not filed yet (outside output/<kind>/)."""
    c = db.connect()
    root_strs = [str(r).rstrip("/") + "/" for r in roots]
    now = time.time()
    taken: set[str] = set()
    out = []
    # asked for by id (a new arrival, a collection just given): any picture. Looked for: only what ComfyUI made, so a
    # file of another kind left in a scanned folder stays where its owner put it
    made = "" if ids is not None else f"(has_meta=1 OR path LIKE '%/{STAGING}/%') AND "  # (what waits in the staging folder was put there to be filed)
    cols = f"SELECT id, path, sha256, made_at, profile, {labels.EFF_COLL} AS collection FROM images WHERE {made}missing = {IMG.PRESENT}"
    # each image is filed in its own space's folder (users.py): output/<slug>/<kind>/<collection>/; root's own at output/ itself
    from . import users
    spaces = {r["id"]: users.folder(sorted_dir, dict(r)) for r in c.execute("SELECT id, slug FROM profiles")} or {0: sorted_dir}
    home = lambda r: spaces.get(r["profile"], sorted_dir)
    if ids is not None:
        rows = c.execute(f"{cols} AND id IN ({','.join('?' * len(ids))}) ORDER BY made_at, id", ids).fetchall() if ids else []
    else:
        filed = [f"{str(d).rstrip('/')}/{k}/%" for d in spaces.values() for k in ("images", *naming.KINDS)]
        rows = c.execute(f"{cols} AND {' AND '.join('path NOT LIKE ?' for _ in filed)} ORDER BY made_at, id", filed).fetchall()
    hidden = lambda p: p.startswith(".") and p != STAGING  # .trash and the like stay; .staging is where new files wait
    rows = [r for r in rows if any(r["path"].startswith(rs) for rs in root_strs) and not any(hidden(p) for p in Path(r["path"]).parts)]
    there: set[tuple[str, str]] = set()  # (folder, content) planned this run: a second copy is a duplicate
    for r in rows:
        src = Path(r["path"])
        if now - (r["made_at"] or 0) < min_age:
            continue
        folder = naming.place(home(r), src, r["collection"])
        if naming.in_place(src, folder, r["sha256"]):
            continue
        if (str(folder), r["sha256"]) in there:  # this content is there already (or will be, this run)
            dst, dup = folder / naming.file_name(r["sha256"], src.suffix), True
        else:
            dst, dup = _free(folder, r["sha256"], src.suffix, taken)
            there.add((str(folder), r["sha256"]))
        taken.add(str(dst))
        out.append({"id": r["id"], "src": str(src), "dst": str(dst), "duplicate": dup})
    return out


def remove_emptied(dirs: set[Path], keep: list[Path]) -> int:
    """Remove the folders files were just moved out of, and their parents, while they are empty.
    Only os.rmdir: a folder with anything in it (say, a file ComfyUI wrote a moment ago) stays.
    Folders in `keep` (the scan roots, the sorted folder) and anything above them always stay, and so does the
    staging folder with everything in it: the engine makes its folder there, then writes into it, and a folder
    removed in between makes the job fail (a job of a second or two often ends between the two)."""
    keep = [k.resolve() for k in keep]
    removed = 0
    for d in sorted(dirs, key=lambda p: len(p.parts), reverse=True):  # deepest first
        d = d.resolve()
        while d not in keep and any(k in d.parents for k in keep) and STAGING not in d.parts:
            try:
                d.rmdir()
            except OSError:  # not empty, gone already, or no permission: leave it
                break
            removed += 1
            d = d.parent
    return removed


def move(sorted_dir: Path, roots: list[Path], min_age: int, dry_run: bool = False, log: Log = print,
         progress: Callable[[int, int], None] | None = None, ids: list[int] | None = None) -> dict:
    c = db.connect()
    todo = plan(sorted_dir, roots, min_age, ids)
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
    emptied: set[Path] = set()
    filed: dict[str, list[int]] = {"moved": [], "gone": []}  # said once done (image.moved, image.gone)
    for i, m in enumerate(todo, 1):
        if progress:
            progress(i, len(todo))
        src, dst = Path(m["src"]), Path(m["dst"])
        if not src.exists():
            c.execute(f"UPDATE images SET missing = {IMG.MISSING} WHERE id=?", (m["id"],))
            c.commit()
            filed["gone"].append(m["id"])
            stats["missing"] += 1
            continue
        if m.get("duplicate"):  # this content is there already: one copy of each image
            dst = sorted_dir / ".trash" / "duplicates" / f"{batch}-{src.name}"
        try:
            dst.parent.mkdir(parents=True, exist_ok=True)
            if dst.exists():  # appeared since planning
                dst = dst.with_name(f"{dst.stem}-{uuid.uuid4().hex[:4]}{dst.suffix}")
            try:
                os.rename(src, dst)
            except OSError:
                shutil.move(str(src), str(dst))  # across filesystems
            st = dst.stat()
            if m.get("duplicate"):
                c.execute(f"UPDATE images SET path=?, missing = {IMG.MISSING} WHERE id=?", (str(dst), m["id"]))
            else:
                c.execute("UPDATE images SET path=?, mtime_ns=?, last_seen=? WHERE id=?", (str(dst), st.st_mtime_ns, time.time(), m["id"]))
            c.execute("INSERT INTO moves(image_id,src,dst,at,batch) VALUES (?,?,?,?,?)", (m["id"], str(src), str(dst), time.time(), batch))
            c.commit()
            filed["gone" if m.get("duplicate") else "moved"].append(m["id"])
            stats["moved"] += 1
            emptied.add(src.parent)
        except Exception as e:
            c.rollback()
            stats["failed"] += 1
            log(f"FAILED {src}: {e}")
    stats["empty_dirs_removed"] = remove_emptied(emptied, [*roots, sorted_dir])
    stats["batch"] = batch
    _said(c, filed)
    log("move done: " + ", ".join(f"{k}={v}" for k, v in stats.items() if k != "plan"))
    return stats


def _said(c, filed: dict[str, list[int]]) -> None:
    """The images filed (image.moved) and those set aside as duplicates or not found (image.gone), by space."""
    from . import events
    for kind, ids in filed.items():
        per: dict[int, list[int]] = {}
        for i in range(0, len(ids), 900):
            part = ids[i:i + 900]
            for r in c.execute(f"SELECT id, profile FROM images WHERE id IN ({','.join('?' * len(part))})", part):
                per.setdefault(r["profile"], []).append(r["id"])
        for profile, got in per.items():
            if kind == "moved":
                events.emit("image.moved", profile, ids=got)
            else:
                events.emit("image.gone", profile, ids=got, how="missing")


def undo(batch: str, keep: list[Path], log: Log = print) -> dict:
    """Put the files of one move batch back where they came from (newest first)."""
    c = db.connect()
    emptied: set[Path] = set()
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
        emptied.add(src.parent)
    removed = remove_emptied(emptied, keep)
    log(f"undo {batch}: {back} of {len(rows)} files put back, {removed} empty folders removed")
    return {"restored": back, "total": len(rows), "empty_dirs_removed": removed}
