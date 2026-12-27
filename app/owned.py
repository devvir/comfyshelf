"""Pictures that are an extension's own: a place drawn for a movie, a picture of somebody of its cast.

They are kept and read as the gallery's pictures are (an id, a thumbnail, a part cut out of them, a job given them), so
whatever works on a picture works on them. They are not in the gallery: not listed, counted or searched there, and
never filed into a collection's folder. Their files are in a folder of their own beside the database, outside the
folders the library scans.

A row's state says it (IMG.OWNED), and every listing of the gallery asks for the states it shows: nothing there has to
leave them out."""
from __future__ import annotations

import hashlib
import sqlite3
from pathlib import Path

from . import events, whole  # noqa: F401
from .states import IMG


class NotKept(ValueError):
    """Why a picture was not kept, as a sentence."""


def folder(settings, profile: int, owner: str) -> Path:
    return settings.data_dir / "owned" / owner / str(profile)


def _row(c: sqlite3.Connection, path: Path, sha: str, profile: int, owner: str) -> int:
    from . import arrival
    iid, _ = arrival.new_image(c, path, sha, path.stat(), profile, events.Batch())  # (nothing is told: it is not the gallery's)
    c.execute(f"UPDATE images SET missing = {IMG.OWNED}, owner = ?, job = NULL WHERE id = ?", (owner, iid))
    return iid


def keep(c: sqlite3.Connection, settings, profile: int, owner: str, name: str, data: bytes) -> int:
    """A picture given by its bytes (from the user's device), kept as this extension's own, as a PNG. Its id. The same
    picture given again is the same one."""
    from . import adding
    if not data:
        raise NotKept("The file is empty.")
    if Path(name or "").suffix.lower() not in adding.PICTURES:
        raise NotKept("This is not a picture ComfyShelf takes. Use PNG, JPEG, WebP, BMP, TIFF or GIF.")
    try:
        data = adding._png(data, None)
    except adding.NotAdded as e:
        raise NotKept(str(e)) from None
    sha = hashlib.sha256(data).hexdigest()
    had = c.execute(f"SELECT id FROM images WHERE sha256 = ? AND profile = ? AND owner = ? AND missing = {IMG.OWNED} LIMIT 1", (sha, profile, owner)).fetchone()
    if had:
        return had["id"]
    dest = folder(settings, profile, owner) / f"{sha[:32]}.png"
    dest.parent.mkdir(parents=True, exist_ok=True)
    whole.write(dest, data)
    iid = _row(c, dest, sha, profile, owner)
    c.commit()
    return iid


def copy(c: sqlite3.Connection, settings, profile: int, owner: str, iid: int) -> int | None:
    """A picture of the gallery made the extension's own too: another picture from then on, with a life of its own (the
    gallery's can be enhanced, moved or deleted, and this one stays as it was). Its file is a hard link where the two
    folders are on one drive, so it takes no room, else a copy. Its id; the same picture taken again is the same one.
    One that is the extension's already is itself. None: no such picture in this space."""
    from . import artifacts
    r = c.execute(f"SELECT id, path, sha256, missing, owner FROM images WHERE id = ? AND profile = ? AND missing IN ({IMG.PRESENT}, {IMG.OWNED})", (iid, profile)).fetchone()
    if r is None or not Path(r["path"]).is_file():
        return None
    if r["missing"] == IMG.OWNED:
        return r["id"] if r["owner"] == owner else None
    had = c.execute(f"SELECT id FROM images WHERE sha256 = ? AND profile = ? AND owner = ? AND missing = {IMG.OWNED} LIMIT 1", (r["sha256"], profile, owner)).fetchone()
    if had:
        return had["id"]
    src = Path(r["path"])
    dest = folder(settings, profile, owner) / f"{r['sha256'][:32]}{src.suffix.lower()}"
    dest.parent.mkdir(parents=True, exist_ok=True)
    if not dest.exists():
        artifacts.fork(src, dest)
    new = _row(c, dest, r["sha256"], profile, owner)
    c.commit()
    return new


def of(c: sqlite3.Connection, profile: int, owner: str, q: str = "", limit: int = 200) -> list[sqlite3.Row]:
    """The extension's pictures in this space, the newest first."""
    return c.execute(f"SELECT id, sha256, path, width, height, first_seen FROM images WHERE profile = ? AND owner = ? AND missing = {IMG.OWNED} ORDER BY id DESC LIMIT ?",
                     (profile, owner, limit)).fetchall()


def drop(c: sqlite3.Connection, profile: int, owner: str, iid: int) -> bool:
    """One of the extension's pictures gone for good, with its file."""
    r = c.execute(f"SELECT path FROM images WHERE id = ? AND profile = ? AND owner = ? AND missing = {IMG.OWNED}", (iid, profile, owner)).fetchone()
    if r is None:
        return False
    Path(r["path"]).unlink(missing_ok=True)
    c.execute("DELETE FROM images WHERE id = ?", (iid,))
    c.commit()
    return True


