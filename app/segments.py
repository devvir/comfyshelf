"""A long video worked on in pieces. A template that works on a whole video holds every frame of it in the machine's
memory, several times over: a 30-second video enlarged twice took more than the machine has. A template that says
"segments" is given such a video a piece at a time instead: each piece is a job of its own, a few frames longer at
both ends than what is kept of it (so the picture does not jump where two pieces meet), and when the last one is done
the pieces are joined into one video, which takes the place of the one it was made from as any template's result does.

The pieces are never the gallery's: each is kept aside as it arrives (owned.py, owner OWNER) and gone once joined.
A piece that fails or is cancelled ends the others: nothing is joined from half a video."""
from __future__ import annotations

import logging
import re
import sqlite3
import threading
import time
from pathlib import Path

from . import events
from .states import IMG, JOB

log = logging.getLogger("comfyshelf.segments")
OWNER = "segments"     # whose the pieces are while they wait (owned.py)
SLICE = "Video Slice"  # ComfyUI's node that reads part of a video: it seeks, so the rest is never decoded
WAITING, JOINING, JOINED, ENDED = "waiting", "joining", "joined", "ended"


def pieces(frames: int, size: int, overlap: int) -> list[tuple[int, int, int, int]]:
    """A video of this many frames as pieces of about `size` frames, alike in length: for each, (the first frame read,
    how many are read, how many of those are dropped at its start, how many are kept). What is read reaches `overlap`
    frames past what is kept, on each side that has a neighbour. One piece: the video is short enough to be worked whole."""
    if size <= 0 or frames <= size + size // 4:
        return [(0, frames, 0, frames)]
    n = -(-frames // size)
    bounds = [round(k * frames / n) for k in range(n + 1)]
    out = []
    for a, b in zip(bounds, bounds[1:]):
        first, last = max(0, a - overlap), min(frames, b + overlap)
        out.append((first, last - first, a - first, b - a))
    return out


def sliced(job: dict, loader: str, start: float, seconds: float) -> dict:
    """The job with only this part of its video read: a slice put between the node that loads the video and all that
    use it. start, seconds: where the part begins, and how long it is."""
    out = {k: {**n, "inputs": dict(n["inputs"])} for k, n in job.items()}
    whole = [loader, 0]
    for n in out.values():
        n["inputs"] = {k: ["segment", 0] if v == whole else v for k, v in n["inputs"].items()}
    out["segment"] = {"class_type": SLICE, "inputs": {"video": whole, "start_time": round(start, 6), "duration": round(seconds, 6), "strict_duration": False},
                      "_meta": {"title": "This piece of the video"}}
    return out


class Asked:
    """One video asked for in pieces: what each piece's job writes as it is queued (sending.Job.also), so the pieces
    are known as one from the first of them on."""

    def __init__(self, c: sqlite3.Connection, profile: int, source: int, beside: str, what: str, keep: bool, total: int):
        self.c, self.profile, self.source, self.beside, self.what, self.keep, self.total = c, profile, source, beside, what, keep, total
        self.id: int | None = None

    def piece(self, n: int, head: int, kept: int, rate: float):
        def also(job: str) -> None:
            if self.id is None:
                self.id = self.c.execute("INSERT INTO segmented (profile, source, beside, what, keep, total, state, created_at) VALUES (?,?,?,?,?,?,?,?)",
                                         (self.profile, self.source, self.beside, self.what, int(self.keep), self.total, WAITING, time.time())).lastrowid
            self.c.execute("INSERT INTO segmented_parts (job, of, n, head, kept, rate) VALUES (?,?,?,?,?,?)", (job, self.id, n, head, kept, rate))
            self.c.execute("INSERT OR REPLACE INTO owned_jobs (job, owner, profile, at) VALUES (?,?,?,?)", (job, OWNER, self.profile, time.time()))
        return also


def arrived(c: sqlite3.Connection, job: str, image: int) -> None:
    """A piece's video is there (kept aside). The last one: they are joined, beside the events."""
    r = c.execute("SELECT of FROM segmented_parts WHERE job = ?", (job,)).fetchone()
    if r is None:
        return
    c.execute("UPDATE segmented_parts SET image = ? WHERE job = ?", (image, job))
    c.commit()
    _join_if_whole(c, r["of"])


def _join_if_whole(c: sqlite3.Connection, of: int) -> None:
    left = c.execute("SELECT count(*) FROM segmented_parts WHERE of = ? AND image IS NULL", (of,)).fetchone()[0]
    s = c.execute("SELECT total, state FROM segmented WHERE id = ?", (of,)).fetchone()
    have = c.execute("SELECT count(*) FROM segmented_parts WHERE of = ?", (of,)).fetchone()[0]
    if s is None or s["state"] != WAITING or left or have < s["total"]:
        return
    threading.Thread(target=_joined, args=(of,), name="join-segments", daemon=True).start()  # a long video is minutes of encoding


def _joined(of: int) -> None:
    from . import db
    try:
        join(db.connect(), of)
    except Exception:  # noqa: BLE001 - said in the log, and the pieces stay for another try (resume)
        log.exception("joining the pieces of a video")
        c = db.connect()
        c.execute("UPDATE segmented SET state = ? WHERE id = ? AND state = ?", (WAITING, of, JOINING))
        c.commit()


def join(c: sqlite3.Connection, of: int) -> int | None:
    """The pieces as one video, beside the one they were made from and in its place, as a template's result is: that
    video becomes its artifact, or stays in the gallery too when that was asked. The pieces are gone. Its id; None
    when it is joined already, or being joined."""
    from . import artifacts, context, media, merging, owned
    if c.execute("UPDATE segmented SET state = ? WHERE id = ? AND state = ?", (JOINING, of, WAITING)).rowcount != 1:
        c.commit()
        return None
    c.commit()
    s = c.execute("SELECT * FROM segmented WHERE id = ?", (of,)).fetchone()
    parts = c.execute("""SELECT p.job, p.head, p.kept, p.rate, p.image, i.path FROM segmented_parts p JOIN images i ON i.id = p.image
                         WHERE p.of = ? ORDER BY p.n""", (of,)).fetchall()
    if len(parts) < s["total"] or not all(Path(p["path"]).is_file() for p in parts):
        raise RuntimeError("a piece of the video is no longer there")
    # by frame: from the first one kept to the last (media.merge takes seconds and keeps both frames: the middle of each)
    cut = [(p["path"], (p["head"] + 0.5) / p["rate"], (p["head"] + p["kept"] - 0.5) / p["rate"]) for p in parts]
    cut[0], cut[-1] = (cut[0][0], None, cut[0][2]), (cut[-1][0], cut[-1][1], None)  # the video's own ends: whatever the piece has
    src = Path(s["beside"])
    src.parent.mkdir(parents=True, exist_ok=True)
    stem = re.sub(r"~[0-9a-f]{8}(?=_\\d+_)", "", src.stem)
    word = re.sub(r"[^0-9A-Za-z]+", " ", s["what"] or "in pieces").strip().lower() or "in pieces"
    dest, k = src.with_name(f"{stem} {word}.mp4"), 2
    while dest.exists():
        dest, k = src.with_name(f"{stem} {word} {k}.mp4"), k + 1
    media.merge(cut, dest)
    first = parts[0]["job"]
    c.executemany("DELETE FROM owned_jobs WHERE job = ?", [(p["job"],) for p in parts])  # the joined video is its first piece's job's, and the gallery's: not one more piece
    c.commit()
    source = c.execute(f"SELECT id, sha256 FROM images WHERE id = ? AND profile = ? AND missing = {IMG.PRESENT}", (s["source"], s["profile"])).fetchone()
    new = merging.filed(c, s["profile"], dest, source["sha256"] if source else None, first)
    if source:  # what it was made from: its artifact, as with every result made from another file
        events.emit("image.followed", s["profile"], was=source["id"], now=new)
        artifacts.keep_original(c, context.settings, source["id"], first, "original", artifacts.before("apply", s["what"]), siblings="('apply')", stay=bool(s["keep"]))
    c.execute("UPDATE segmented SET state = ? WHERE id = ?", (JOINED, of))
    c.commit()
    for p in parts:
        owned.drop(c, s["profile"], OWNER, p["image"])
    return new


def ended(c: sqlite3.Connection, job: str, state: str) -> list[str]:
    """A piece's job failed or was cancelled: there will be no whole video, so the pieces made are dropped and the
    jobs still waiting or running are the caller's to cancel. Their ids."""
    r = c.execute("SELECT p.of, s.state, s.profile FROM segmented_parts p JOIN segmented s ON s.id = p.of WHERE p.job = ?", (job,)).fetchone()
    if r is None or r["state"] != WAITING or state not in (JOB.FAILED, JOB.CANCELLED):
        return []
    from . import owned
    c.execute("UPDATE segmented SET state = ? WHERE id = ?", (ENDED, r["of"]))
    c.commit()
    rows = c.execute("SELECT job, image FROM segmented_parts WHERE of = ?", (r["of"],)).fetchall()
    for p in rows:
        if p["image"]:
            owned.drop(c, r["profile"], OWNER, p["image"])
    marks = ",".join("?" * len(rows))
    return [x[0] for x in c.execute(f"SELECT id FROM queue WHERE id IN ({marks}) AND state IN ('{JOB.WAITING}', '{JOB.RUNNING}')", [p["job"] for p in rows])]


def resume(c: sqlite3.Connection) -> int:
    """After a restart: a join that was under way is made again, and pieces that were all there are joined. How many."""
    c.execute("UPDATE segmented SET state = ? WHERE state = ?", (WAITING, JOINING))
    c.commit()
    sets = [r[0] for r in c.execute("SELECT id FROM segmented WHERE state = ?", (WAITING,))]
    for of in sets:
        _join_if_whole(c, of)
    return len(sets)
