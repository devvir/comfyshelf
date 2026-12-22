"""What another ComfyShelf reads of this one when it imports it (notes/design/import.md): a summary, a consistent copy
of the database, the files of each kind, and one file at a time. Root's alone (routes/export.py): root sees every
space. Nothing here changes anything."""
from __future__ import annotations

import hashlib
import sqlite3
from pathlib import Path

from . import context, db
from .migrations import steps
from .states import IMG, JOB

SMALL = 64 << 20  # files up to this size are listed with their content hash (workflows, uploads); bigger ones with size


def roots() -> dict[str, Path | None]:
    """Each kind of file and its folder in this install (None: this install has none of that kind)."""
    s = context.settings
    comfy = s.comfy_dir
    return {"images": s.scan_dirs[0] if s.scan_dirs else None,
            "models": comfy / "models" if comfy else None,
            "uploads": comfy / "input" if comfy else None,
            "workflows": comfy / "user" / "default" / "workflows" if comfy else None,
            "templates": s.data_dir / "templates"}


def version() -> int:
    """The database's version: how many migrations it has had."""
    return len(steps())


def import_version() -> int:
    """The last migration that changed what an import reads. An install refuses to import from one whose import
    version it has not reached: every other difference in version leaves imports working."""
    from .migrations import import_version as last
    return last()


def _hash(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


_hashes: dict[tuple[str, int, int], str] = {}  # (path, size, mtime) -> sha256: a file read once, not on each list


def _hash_kept(p: Path, st) -> str:
    k = (str(p), st.st_size, st.st_mtime_ns)
    if k not in _hashes:
        _hashes[k] = _hash(p)
    return _hashes[k]


def _walk(kind: str, hashed: bool = True) -> list[dict]:
    root = roots().get(kind)
    if root is None or not root.is_dir():
        return []
    out = []
    for p in sorted(root.rglob("*")):
        if not p.is_file() or any(part.startswith(".") for part in p.relative_to(root).parts):
            continue  # a hidden file or folder: the staging folder, thumbnails, a pack's own
        st = p.stat()
        out.append({"path": p.relative_to(root).as_posix(), "size": st.st_size,
                    "sha256": _hash_kept(p, st) if hashed and st.st_size <= SMALL else None})
    return out


def _images(trash: bool) -> list[dict]:
    """The images and videos in the output folder, by space: from the database, which knows their content hash."""
    root = roots()["images"]
    if root is None:
        return []
    c = db.connect()
    state = IMG.TRASHED if trash else IMG.PRESENT
    rows = c.execute("SELECT i.path, i.size, i.sha256, p.slug FROM images i LEFT JOIN profiles p ON p.id = i.profile "
                     "WHERE i.missing = ?", (state,)).fetchall()
    out = []
    for r in rows:
        try:
            rel = Path(r["path"]).relative_to(root).as_posix()
        except ValueError:
            continue  # scanned from another folder (read only): not this install's own
        out.append({"path": rel, "size": r["size"] or 0, "sha256": r["sha256"], "space": r["slug"]})
    return out


def _artifacts() -> list[dict]:
    """What jobs kept along the way, outside the gallery (artifacts.py): by the folder they are in under the output
    folder's .artifacts/, with the row they belong to (its id) and their job."""
    root = roots()["images"]
    if root is None:
        return []
    out = []
    for r in db.connect().execute("SELECT id, job, path, sha256 FROM artifacts ORDER BY id"):
        p = Path(r["path"])
        try:
            rel = p.relative_to(root).as_posix()
            st = p.stat()
        except (ValueError, OSError):
            continue  # gone, or outside this install's output folder
        out.append({"path": rel, "size": st.st_size, "sha256": r["sha256"] or _hash_kept(p, st), "id": r["id"], "job": r["job"]})
    return out


def files(kind: str, hashed: bool = True) -> list[dict]:
    """The files of a kind: path (from its folder), size, content hash (None for a big file not yet hashed, and for
    every file of a folder when not hashed: what a count needs)."""
    if kind == "images":
        return _images(trash=False)
    if kind == "trash":
        return _images(trash=True)
    if kind == "artifacts":
        return _artifacts()
    if kind == "models":
        cached = {r["path"]: r["sha256"] for r in db.connect().execute("SELECT path, sha256 FROM model_files")}
        return [f | {"sha256": f["sha256"] or cached.get(f["path"])} for f in _walk(kind, hashed)]
    return _walk(kind, hashed)


KINDS = ("images", "trash", "artifacts", "models", "uploads", "workflows", "templates")
HIDDEN = {"trash": ".trash", "artifacts": ".artifacts"}  # the one hidden folder each of these kinds reads


def path_of(kind: str, rel: str) -> Path | None:
    """A file of a kind, by its path from the kind's folder; None when it is not one (outside the folder, hidden)."""
    root = roots().get("images" if kind in HIDDEN else kind)
    parts = rel.split("/") if rel else []
    if kind in HIDDEN and parts[:1] == [HIDDEN[kind]]:  # the trash and the artifacts: the one hidden folder each reads
        parts = parts[1:]
    if root is None or not parts or rel.startswith("/") or any(part in ("..", "") or part.startswith(".") for part in parts):
        return None
    p = (root / rel).resolve()
    try:
        p.relative_to(root.resolve())
    except ValueError:
        return None
    return p if p.is_file() else None


def summary() -> dict:
    """Who and what this install holds, counted: what the import's look stage shows before anything is fetched."""
    c = db.connect()
    users = [{"name": r["name"], "role": r["role"], "disabled": bool(r["disabled"])}
             for r in c.execute("SELECT name, role, disabled FROM users ORDER BY id")]
    spaces = [{"slug": r["slug"], "name": r["name"], "owner": r["owner"]}
              for r in c.execute("SELECT p.slug, p.name, u.name AS owner FROM profiles p LEFT JOIN users u ON u.id = p.owner ORDER BY p.id")]
    kinds = {}
    for k in KINDS:
        fs = files(k, hashed=False)  # counted: nothing read
        kinds[k] = {"n": len(fs), "bytes": sum(f["size"] for f in fs)}
    waiting = c.execute("SELECT COUNT(*) FROM queue WHERE state = ?", (JOB.WAITING,)).fetchone()[0]
    from .manager import read_packs
    try:
        packs = [{"url": p.url, "commit": p.commit} for p in read_packs()[1]]
    except OSError:
        packs = []
    return {"version": version(), "import_version": import_version(), "users": users, "spaces": spaces, "kinds": kinds, "queued": waiting, "packs": packs}


def database_copy(dest: Path) -> Path:
    """A consistent copy of the database, made while the app runs (SQLite's backup), without what signs this
    install's sessions or opens the sites' accounts: each user's session key, and the secret settings (an account's
    token). The passwords stay: the import brings them on purpose, as hashes."""
    from . import prefs
    src = sqlite3.connect(db._path)
    try:
        out = sqlite3.connect(dest)
        with out:
            src.backup(out)
            out.execute("UPDATE users SET key = ''")
            gone = [k for (k,) in out.execute("SELECT key FROM settings WHERE key LIKE ?", (prefs.KEY + "%",))
                    if prefs.secret(k[len(prefs.KEY):])]
            out.executemany("DELETE FROM settings WHERE key = ?", [(k,) for k in gone])
        out.execute("VACUUM")  # the removed values gone from the file's free pages too
        out.close()
    finally:
        src.close()
    return dest
