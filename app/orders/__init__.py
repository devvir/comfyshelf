"""What is asked for the library's files: a picture generated again, 200 of them converted to video, a page of the gallery
enhanced, a video extended, a thousand images inspected. Every one of them comes in by ask(), and nothing else puts
such jobs in the queue.

Asked for several files, the request is a put: what was asked is stored (a row in orders) and answered. A worker
(background/orders.py) makes it into jobs, some files at a time, each part in the queue as soon as it is worked out, so
the first jobs run while the rest are still being added. What was asked survives a restart, and goes on from where it
was. One file is worked out at once (unless it is for hundreds of seeds): it takes a moment, and the window can say what
is wrong with it.

Each kind of work is a module of this folder, found by name. It says how a file becomes jobs, and no more:

    work(c, sources, request) -> Outcome   the jobs of these files, put in the queue (sending.queue)
    each(request) -> int                   the most jobs one file makes (room kept for them at the top of the queue)
    multiple() -> int                      files that go in one job (optional; 1)

work raises GenError for what is wrong with the whole request, which ends it, and ComfyError when it cannot go on without
an engine that is not answering: it is tried again."""
from __future__ import annotations

import importlib
import json
import logging
import time
from collections import Counter
from dataclasses import asdict, dataclass, field
from typing import Any

from .. import comfy, context, db, events, jobqueue, users
from ..choosing import GenError

log = logging.getLogger("comfyshelf.orders")
AT_ONCE = 500  # jobs one file may get within the request: under a quarter of a second
PART_S = 0.3  # about how long the files taken at a time take: the jobs of each part are in the queue at its end


@dataclass
class Outcome:
    sent: int = 0      # jobs queued (Inspect: files)
    skipped: int = 0   # made or queued already, or not files the work is for
    failed: int = 0
    reasons: dict[str, int] = field(default_factory=dict)  # why files failed, and how many

    def add(self, o: "Outcome") -> "Outcome":
        return Outcome(self.sent + o.sent, self.skipped + o.skipped, self.failed + o.failed, dict(Counter(self.reasons) + Counter(o.reasons)))


def _nobody() -> None:
    """Put in its place by the worker (background/orders.py)."""


wake = _nobody
_size: dict[int, int] = {}  # how many files the order's next part takes, from how long the last one took


def _kind(name: str):
    """A kind of work: a module of this folder, or one an extension adds (ORDERS, by name)."""
    from .. import extensions
    theirs = next((kinds[name] for _e, kinds in extensions.of("ORDERS") if name in kinds), None)
    return theirs or importlib.import_module(f"{__name__}.{name}")


def _reasons(why: dict[str, int]) -> list[str]:
    """Why files failed, the most common first, as said."""
    return [f"{n} × {w}" if n > 1 else w for w, n in Counter(why).most_common(4)]


def _room(c, kind: str, n: int, request: dict, front: bool) -> tuple[float | None, float]:
    return jobqueue.room_at_top(c, n * _kind(kind).each(request)) if front else (None, 0.0)


NOTHING = {"sent": 0, "adding": 0, "skipped": 0, "failed": 0, "reasons": [], "prompt_ids": []}  # the answer to a request that asked for no job


def ask(c, kind: str, sources: list, request: dict[str, Any], front: bool = False) -> dict:
    """What a request asks for these files: its jobs queued now for one, stored for several (schemas
    Queued). front: at
    the top of the queue, in the files' order."""
    if not sources:
        raise GenError("No files are selected.")
    if len(sources) > 1 or _kind(kind).each(request) > AT_ONCE:
        return {**NOTHING, "adding": _put(c, kind, sources, request, front)}
    with jobqueue.laid(*_room(c, kind, 1, request, front)) as line:
        out = _kind(kind).work(c, sources, request)
    return {"sent": out.sent, "adding": 0, "skipped": out.skipped, "failed": out.failed, "reasons": _reasons(out.reasons), "prompt_ids": line.ids}


def _put(c, kind: str, sources: list, request: dict[str, Any], front: bool) -> int:
    """Store what was asked for these files. How many."""
    w = users.current()
    if w and not w.can_add:
        raise PermissionError(f"This space belongs to {w.profile['name']}. Jobs cannot be queued in it.")
    place, step = _room(c, kind, len(sources), request, front)
    c.execute("INSERT INTO orders (kind, profile, user, sources, request, total, place, step, created_at) VALUES (?,?,?,?,?,?,?,?,?)",
              (kind, users.profile_id(), w.user["id"] if w else None, json.dumps(sources), json.dumps(request), len(sources), place, step, time.time()))
    c.commit()
    events.emit("queue.changed", users.profile_id())
    wake()
    return len(sources)


def left(c, profile: int | None = None) -> int:
    """How many files are still to be made into jobs (of a space; None: of all)."""
    return c.execute(f"SELECT coalesce(SUM(total - done), 0) FROM orders{'' if profile is None else ' WHERE profile = ?'}", () if profile is None else (profile,)).fetchone()[0]


def drop(c, profile: int | None = None) -> int:
    """Nothing more of what was asked is added (in a space; None: in all). The jobs already added stay. How many files."""
    n = left(c, profile)
    c.execute(f"DELETE FROM orders{'' if profile is None else ' WHERE profile = ?'}", () if profile is None else (profile,))
    c.commit()
    if n:
        events.emit("queue.changed", profile)
    return n


def round(c) -> bool:
    """The next part of the first order that can go on. Whether there may be more to do at once."""
    for (oid,) in c.execute("SELECT id FROM orders ORDER BY id").fetchall():
        try:
            if _part(c, oid):
                return True
        except comfy.ComfyError as e:  # the engine away, and something only it knows is needed: at the next round
            c.rollback()
            log.info("order %s waits for the engine: %s", oid, e)
    return False


def _part(c, oid: int) -> bool:
    """The order's next files made into jobs."""
    o = c.execute("SELECT * FROM orders WHERE id = ?", (oid,)).fetchone()
    if o is None:
        return True
    try:
        kind = _kind(o["kind"])
    except ModuleNotFoundError as e:  # asked of a version (or an extension) that had it: dropped, or nothing after it would be added
        if e.name != f"{__name__}.{o['kind']}":
            raise
        log.warning("order %s is of a kind there is no more: %s", oid, o["kind"])
        lost = o["total"] - o["done"]
        c.execute("DELETE FROM orders WHERE id = ?", (oid,))
        c.commit()
        events.emit("order.done", o["profile"], user=o["user"], sent=0, skipped=0, failed=lost, reasons=[f"{lost} × ComfyShelf can no longer make these jobs."])
        events.emit("queue.changed", o["profile"])
        return True
    request, sources = json.loads(o["request"]), json.loads(o["sources"])
    by = getattr(kind, "multiple", lambda: 1)()
    n = max(1, _size.get(oid, 4) // by) * by
    part, began, over = sources[o["done"]:o["done"] + n], time.monotonic(), None
    with jobqueue.laid(o["place"], o["step"] or 0.0) as line:
        try:
            with users.being(c, o["user"], o["profile"]):
                out = kind.work(c, part, {**request, "batch": f"order-{oid}"})
        except comfy.ComfyError:
            raise
        except (GenError, PermissionError) as e:  # wrong for every file, or at a limit: nothing more of it can be added
            c.rollback()
            over = len(sources) - o["done"] - len(line.ids)
            out = Outcome(sent=len(line.ids), failed=over, reasons={str(e): over})
        except Exception:  # noqa: BLE001 - these files are left out; the others still have their turn
            log.exception("order %s", oid)
            c.rollback()
            lost = max(0, len(part) - len(line.ids))
            out = Outcome(sent=len(line.ids), failed=lost, reasons={"ComfyShelf could not work out the job. Its log says why.": lost})
    took = time.monotonic() - began
    _size[oid] = max(1, min(500, int(n * max(0.25, min(4.0, PART_S / max(took, 0.001))))))
    out = Outcome(**json.loads(o["outcome"] or "{}")).add(out)
    done = len(sources) if over is not None else o["done"] + len(part)
    kept = c.execute("UPDATE orders SET done = ?, place = ?, outcome = ? WHERE id = ?", (done, line.place, json.dumps(asdict(out)), oid)).rowcount
    if not kept:  # stopped while this part was worked out: its jobs go too
        c.commit()
        jobqueue.cancel(c, context.comfy_client, line.ids, wait=False)
    elif done >= len(sources):
        c.execute("DELETE FROM orders WHERE id = ?", (oid,))
        c.commit()
        events.emit("order.done", o["profile"], user=o["user"], sent=out.sent, skipped=out.skipped, failed=out.failed, reasons=_reasons(out.reasons))
        events.emit("queue.changed", o["profile"])
    c.commit()
    if not kept or done >= len(sources):
        _size.pop(oid, None)
    return True


def tick() -> None:
    """One part, and the next at once when there is more: the worker can be stopped between two."""
    if round(db.connect()):
        wake()
