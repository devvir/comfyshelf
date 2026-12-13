"""Images that look alike. "Similar" in the gallery shows the images closest to one, by a measure of likeness: what
is in the picture, how it is laid out, or whether it is the same picture. A measure is a file in this folder (found
by its name): what it keeps for an image, and how close two of those are. A new measure is a new file.

What a measure keeps is worked out once per image, from its thumbnail, in the background, as a reaction to the image
arriving (listeners/looks.py, the worker in background/looks.py), and kept by the file's content (the looks table),
like scores. Nothing is worked out while a page waits.

Comparing is done in memory: one image against every other of its space is one array operation, a few thousandths
of a second for tens of thousands of images. The gallery reads the result through the SQL function look_close
(register), so "similar" filters, sorts and pages like any other value (attributes/modules/core_similar.py).

Closeness is a number from 0 (nothing alike) to 100 (the same): each measure maps its own distance onto it, so one
slider serves them all."""
from __future__ import annotations

import collections
import importlib
import logging
import pkgutil
import sqlite3
import threading
import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image

from .. import db
from ..states import IMG

log = logging.getLogger(__name__)
KEPT = f"({IMG.PRESENT}, {IMG.TRASHED})"  # the images that have a file to look at


@dataclass(frozen=True)
class Measure:
    id: str
    label: str                 # in the menu: "Content"
    about: str                 # a few words: what it finds
    order: int                 # its place in the menu
    default: int               # how close counts, unless the user set another (0-100)
    dtype: str = "uint8"       # what a kept value is made of
    stored: bool = True        # kept in the looks table, worked out by this app (else read from where it is: rows)
    size: int = 0              # the bytes of a kept value: one of another length is from an older way of working it out, and is worked out again

    def of(self, small: Image.Image) -> np.ndarray | None:
        """What is kept for an image, from its thumbnail (RGB); None: nothing can be said of it."""
        raise NotImplementedError

    def close(self, one: np.ndarray, all_: np.ndarray) -> np.ndarray:
        """How close each row of all_ is to one: 0 to 100."""
        raise NotImplementedError

    def ready(self, values: np.ndarray) -> np.ndarray:
        """Every image's value as close() wants it (all_), made once when the values are read."""
        return values

    def rows(self, c: sqlite3.Connection, profile: int) -> list[tuple[int, bytes]]:
        """A space's images that have a value: (image id, the value). A measure kept elsewhere reads its own."""
        return c.execute(f"""SELECT i.id, l.v FROM images i JOIN looks l ON l.sha256 = i.sha256 AND l.measure = ?
                             WHERE i.profile = ? AND i.missing IN {KEPT} AND length(l.v) = ?""", (self.id, profile, self.size)).fetchall()

    def stamp(self, c: sqlite3.Connection, profile: int) -> tuple:
        """Changes when rows() would: what was read is kept until then."""
        return (*c.execute("SELECT count(*), max(rowid) FROM looks WHERE measure = ?", (self.id,)).fetchone(),
                *c.execute(f"SELECT count(*), max(id) FROM images WHERE profile = ? AND missing IN {KEPT}", (profile,)).fetchone())


_measures: dict[str, Measure] = {}


def all() -> list[Measure]:  # noqa: A001 - looks.all(), like attributes.all()
    if not _measures:
        for m in pkgutil.iter_modules(__path__):
            if not m.name.startswith("_"):
                one = importlib.import_module(f"{__name__}.{m.name}").MEASURE
                _measures[one.id] = one
    return sorted(_measures.values(), key=lambda m: m.order)


def get(mid: str) -> Measure | None:
    all()
    return _measures.get(mid)


# ---------------------------------------------------------------- what is kept: worked out in the background
_wake = threading.Event()
_idle_until = 0.0  # nothing was left to work out: not looked for again before this, unless images arrive
IDLE_S = 30


_moved: set[int] = set()  # images whose file was not where its row said (moved a moment ago, or gone): passed over until the next arrival


def wake() -> None:
    """Images arrived: the worker looks now, not at its next round."""
    _moved.clear()
    _wake.set()


def pending() -> bool:
    return _wake.is_set()


def work(thumb_dir: Path, batch: int = 20) -> int:
    """Some images get what the measures keep of them (the newest first); how many values were written. An image
    nothing can be said of gets an empty value, so it is not tried again."""
    from .. import thumbs
    global _idle_until
    if not _wake.is_set() and time.time() < _idle_until:
        return 0
    c, done = db.connect(), 0
    _wake.clear()
    for m in all():
        if not m.stored:
            continue
        todo = c.execute(f"""SELECT i.id, i.path, i.sha256 FROM images i WHERE i.missing IN {KEPT}
                             AND NOT EXISTS (SELECT 1 FROM looks l WHERE l.sha256 = i.sha256 AND l.measure = ? AND length(l.v) IN (0, ?))
                             ORDER BY i.id DESC LIMIT ?""", (m.id, m.size, batch + len(_moved))).fetchall()
        out = []
        for r in todo:
            if r["id"] in _moved:
                continue
            v = None
            try:
                with Image.open(thumbs.make(thumb_dir, Path(r["path"]), r["sha256"])) as im:
                    v = m.of(im.convert("RGB"))
            except FileNotFoundError:  # moved since its row was read (a collection, the trash): the next round has its new place
                again = c.execute("SELECT path FROM images WHERE id = ?", (r["id"],)).fetchone()
                if again and again["path"] == r["path"]:
                    _moved.add(r["id"])  # not moved: gone. Not asked about again until images arrive (a scan settles it)
                else:
                    _wake.set()
                continue
            except Exception as e:  # noqa: BLE001 - a broken file: kept as "nothing to say", not tried again
                log.debug("no %s for %s: %s", m.id, r["path"], e)
            out.append((r["sha256"], m.id, b"" if v is None else np.ascontiguousarray(v, dtype=m.dtype).tobytes(), time.time()))
        if out:
            c.executemany("INSERT OR REPLACE INTO looks (sha256, measure, v, at) VALUES (?,?,?,?)", out)
            c.commit()
            done += len(out)
    if done:
        _wake.set()  # there may be more: no pause before the next round
    else:
        _idle_until = time.time() + IDLE_S
    return done


def cut(mid: str) -> int:
    """How close counts for the request's user, by this measure: their setting, else the measure's own."""
    from .. import prefs
    m = get(mid)
    try:
        return int(prefs.mine(f"gallery.similar.{mid}"))
    except Exception:  # noqa: BLE001 - a measure with no setting of its own
        return m.default if m else 0


def coverage(c: sqlite3.Connection, profile: int) -> dict[str, tuple[int, int]]:
    """Each measure's (images with a value, images) in a space: what the page says while the library is worked through."""
    of = c.execute(f"SELECT count(*) FROM images WHERE profile = ? AND missing IN {KEPT}", (profile,)).fetchone()[0]
    return {m.id: (len(_table(c, profile, m)[0]), of) for m in all()}


# ---------------------------------------------------------------- comparing: in memory
_tables: dict[tuple[int, str], tuple[tuple, np.ndarray, np.ndarray]] = {}   # (space, measure) -> (as of, image ids, their values: a row each)
_asked: collections.OrderedDict[str, dict[int, float]] = collections.OrderedDict()  # a comparison made: image id -> closeness
ASKED = 24  # comparisons kept (each query of a page reads one several times)


def _table(c: sqlite3.Connection, profile: int, m: Measure) -> tuple[np.ndarray, np.ndarray]:
    now = m.stamp(c, profile)
    hit = _tables.get((profile, m.id))
    if hit and hit[0] == now:
        return hit[1], hit[2]
    rows = m.rows(c, profile)
    width = max((len(r[1]) for r in rows), default=0)
    rows = [r for r in rows if len(r[1]) == width]  # (a measure kept elsewhere: only the values of one length compare)
    ids = np.fromiter((r[0] for r in rows), dtype=np.int64, count=len(rows))
    vals = np.frombuffer(b"".join(r[1] for r in rows), dtype=m.dtype).reshape(len(rows), -1) if rows else np.zeros((0, 0), dtype=m.dtype)
    vals = m.ready(vals) if len(rows) else vals
    _tables[(profile, m.id)] = (now, ids, vals)
    return ids, vals


def compare(c: sqlite3.Connection, profile: int, image_id: int, mid: str) -> str | None:
    """Every image of the space compared with this one, by this measure, made ready for look_close: the name the
    comparison goes by (None: no such measure, or nothing is kept of this image yet)."""
    m = get(mid)
    if m is None:
        return None
    ids, vals = _table(c, profile, m)
    at = np.flatnonzero(ids == image_id)
    if not len(at):
        return None
    name = f"{profile}:{mid}:{image_id}:{len(ids)}:{int(ids[-1]) if len(ids) else 0}"
    if name not in _asked:
        close = np.clip(m.close(vals[at[0]], vals), 0, 100)
        _asked[name] = dict(zip(ids.tolist(), np.round(close, 2).tolist()))
        while len(_asked) > ASKED:
            _asked.popitem(last=False)
    _asked.move_to_end(name)
    return name


def near(c: sqlite3.Connection, profile: int, image_id: int, mid: str, cut: float) -> int | None:
    """How many other images of the space are at least this close to this one (None: it cannot be compared yet)."""
    name = compare(c, profile, image_id, mid)
    if name is None:
        return None
    return sum(1 for i, v in _asked[name].items() if v >= cut and i != image_id)


def _close(image_id: int, name: str) -> float | None:
    got = _asked.get(name)
    return got.get(image_id) if got else None


def register(conn: sqlite3.Connection) -> None:
    conn.create_function("look_close", 2, _close)
