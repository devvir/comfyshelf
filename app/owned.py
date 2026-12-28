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
import time
from pathlib import Path

from . import events, whole
from .states import IMG


TASKS = "tasks"  # the owner of pictures brought from a device for one task (the top bar's New task): what is made keeps them as what it started from
CORE = (TASKS,)  # owners that are ComfyShelf's own, not an extension's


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
    events.emit("owned.changed", profile, owner=owner)
    return iid


def copy(c: sqlite3.Connection, settings, profile: int, owner: str, iid: int) -> int | None:
    """A picture of the gallery made the extension's own too: another picture from then on, with a life of its own (the
    gallery's can be enhanced, moved or deleted, and this one stays as it was). Its file is a hard link where the two
    folders are on one drive, so it takes no room, else a copy. Its id; the same picture taken again is the same one.
    One that is the extension's already is itself. None: no such picture in this space."""
    from . import artifacts
    for wait in (0.1, 0.3, 0.6, None):  # (a new file is filed into its folder a moment before its row says where it is)
        r = c.execute(f"SELECT id, path, sha256, missing, owner FROM images WHERE id = ? AND profile = ? AND missing IN ({IMG.PRESENT}, {IMG.OWNED})", (iid, profile)).fetchone()
        if r is None or Path(r["path"]).is_file() or wait is None:
            break
        time.sleep(wait)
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
    events.emit("owned.changed", profile, owner=owner)
    return new


def expect(c: sqlite3.Connection, jobs, owner: str, profile: int) -> None:
    """These jobs make pictures for the extension: each one, when it arrives, is the extension's own (arrived)."""
    jobs = list(jobs)
    c.executemany("INSERT OR REPLACE INTO owned_jobs (job, owner, profile, at) VALUES (?,?,?,?)", [(j, owner, profile, time.time()) for j in jobs])
    c.execute("DELETE FROM owned_jobs WHERE at < ?", (time.time() - 30 * 86400,))  # (a job long gone)
    c.commit()
    # a quick job's picture can be there before this is said (the jobs are queued first): taken now, as it would have been
    from . import context
    marks = ",".join("?" * len(jobs))
    for r in c.execute(f"SELECT id, job FROM images WHERE profile = ? AND missing = {IMG.PRESENT} AND job IN ({marks})", (profile, *jobs)).fetchall() if jobs else []:
        arrived(c, context.settings, profile, r["id"], r["job"])


def arrived(c: sqlite3.Connection, settings, profile: int, iid: int, job: str | None) -> bool:
    """A new picture of the gallery that a job made for an extension: taken as the extension's own, and gone from the
    gallery for good (it was never meant for it). False: not such a picture."""
    from . import trash
    r = c.execute("SELECT owner FROM owned_jobs WHERE job = ? AND profile = ?", (job, profile)).fetchone() if job else None
    if r is None:
        return False
    new = None
    for wait in (0.3, None):  # (its file moved between the look and the link: once more, from where it is)
        try:
            new = copy(c, settings, profile, r["owner"], iid)
            break
        except OSError:
            if wait is None:
                break
            time.sleep(wait)
    if new is None:
        return False
    row = c.execute("SELECT sha256 FROM images WHERE id = ?", (iid,)).fetchone()
    if row is not None:
        trash.delete(c, settings, profile, [(iid, row["sha256"][:12])])
        trash.destroy(c, settings, profile, [iid])
    events.emit("owned.changed", profile, owner=r["owner"], job=job, id=new)  # (made by a job: which one, and what it made)
    return True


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
    events.emit("owned.changed", profile, owner=owner)
    return True




KEPT_FOR = 7 * 86400  # seconds a picture brought for one task is kept: long enough to queue it again from the window


def spent(c: sqlite3.Connection, now: float | None = None) -> int:
    """Pictures brought for one task (TASKS) that no task needs any more, let go: brought more than a week ago, and
    not a picture a waiting or running job was given. What was made from one keeps its own copy, as what it started
    from (artifacts.keep_input). How many went."""
    from .states import ACTIVE, sql_in
    now, gone = now or time.time(), 0
    rows = c.execute(f"SELECT id, path, profile FROM images WHERE owner = ? AND missing = {IMG.OWNED} AND first_seen < ?", (TASKS, now - KEPT_FOR)).fetchall()
    if not rows:
        return 0
    given = " ".join(r[0] or "" for r in c.execute(f"SELECT inputs FROM queue WHERE state IN {sql_in(ACTIVE)} AND inputs IS NOT NULL"))
    for r in rows:
        if Path(r["path"]).name not in given:
            gone += drop(c, r["profile"], TASKS, r["id"])
    return gone
