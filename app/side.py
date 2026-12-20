"""The side engines: small engines beside each card's, for quick jobs that must not wait behind a long one, nor hold
one up (an Inspect run of Counts alone). ./shelf writes up to sixteen per card (side-CARD-NUMBER), under a profile of
their own; the builder starts as many per card as wanted, and stops the rest.

How many is root's setting (comfy.side.per_card): a number for every card, Off, or Auto. Auto runs them only while
the side lane has jobs (stopped a few minutes after its last), on the card kept for Inspect, or on every card when
none is. It adds engines while the card has memory to spare and the machine has RAM to spare, and learns what one
engine takes from how much the card's free memory and the machine's free RAM fell when it last added or stopped some:
whatever else uses the card (another program, the card's own engine) is counted as it is.

A job queued with the lane "side" is theirs while any of them runs: the cards' engines pass over it, and a side
engine takes nothing else. With none running, the cards take it as any other job, so nothing waits for an engine
that is off.

Root may also keep one card for Inspect (comfy.side.reserve). While Inspect jobs wait, that card's engine takes only
those (the side lane's too), and the other cards none of them. When none waits, the card takes any job again. A job
it is running when Inspect jobs arrive finishes first."""
from __future__ import annotations

import logging
import os
import threading
import time

from . import engines, prefs

log = logging.getLogger(__name__)

LANE = "side"        # Counts alone: the side engines' while one runs, else the reserved card's, else any card's
INSPECT = "inspect"  # any other Inspect job: the reserved card's while it is reserved, else any card's
_asked = 0.0   # when the builder was last asked to start or stop them
_wanted: dict[int, int] | None = None  # what it last started and stopped, per card
_asking = False  # a request to the builder on its way


def reserved() -> int:
    """The card kept for Inspect while Inspect jobs wait (from 1); 0: none."""
    try:
        return int(prefs.now().comfy.side.reserve)
    except Exception:  # noqa: BLE001
        return 0


def per_job() -> int:
    """How many images an Inspect job checks."""
    try:
        return max(1, int(prefs.now().comfy.side.per_job))
    except Exception:  # noqa: BLE001
        return 1


def per_card() -> int | None:
    """Root's number of side engines for every card; None: Auto."""
    try:
        v = str(prefs.now().comfy.side.per_card)
    except Exception:  # noqa: BLE001 - no settings (a test's bare database)
        return 0
    return None if v == "auto" else int(v)


def wanted(all_: engines.Engines) -> dict[int, int]:
    """How many side engines each card (from 1) is meant to run now."""
    n = per_card()
    cards = {(engines.side_of(e.id) or (0, 0))[0] for e in all_.side}
    if n is not None:
        return {k: n for k in cards}
    return {k: auto.get(k, {}).get("n", 0) for k in cards}


def on(all_: engines.Engines) -> list[engines.Engine]:
    """The side engines meant to run now (the first ones of each card, as many as wanted), whether or not they answer yet."""
    want = wanted(all_)
    return [e for e in all_.side if (s := engines.side_of(e.id)) and s[1] <= want.get(s[0], 0)]


# ---------------------------------------------------------------- Auto: as many as the card and the machine have room for
GIB = 1 << 30
MARGIN = 2 * GIB        # left free on the card
RAM_MARGIN = 8 * GIB    # left free in the machine's memory
CPU_KEEP = 2            # processor threads left to everything else: each side engine uses one (./shelf sets it) to read
                        # and prepare the pictures its detectors look at
VRAM_GUESS = 2 * GIB    # what one side engine takes of its card, until it is measured
RAM_GUESS = 3 * GIB     # and of the machine's memory
SETTLE = 20.0           # seconds after a change before the next, at least: the engines started, their figures read
SETTLE_MAX = 180.0      # and at most: until then, each engine started has finished a job (only then does it hold
                        # what it takes while working, so what it takes is not measured short)
STEP = 4                # engines added at most at once (each step measured before the next)
IDLE = 300.0            # seconds without side-lane jobs before they are all stopped
EVERY = 5.0             # seconds between two looks
auto: dict[int, dict] = {}   # per card: n (wanted), at (when changed), was (n before), free/mem (when changed), vram, ram
_looked, _busy_at = 0.0, 0.0


def _mem_available() -> int | None:
    """The machine's memory free for programs (a container reads the machine's own)."""
    try:
        for line in open("/proc/meminfo"):
            if line.startswith("MemAvailable:"):
                return int(line.split()[1]) * 1024
    except OSError:
        pass
    return None


def plan(c, all_: engines.Engines, now: float | None = None, mem: int | None = None, cpus: int | None = None) -> dict[int, int]:
    """Auto's numbers for each card, worked out again (at most every few seconds; from the queue's worker)."""
    global _looked, _busy_at
    now = time.time() if now is None else now
    if now - _looked < EVERY:
        return {k: a["n"] for k, a in auto.items()}
    _looked = now
    if c.execute("SELECT 1 FROM queue WHERE lane = ? AND state IN ('waiting', 'running') LIMIT 1", (LANE,)).fetchone():
        _busy_at = now
    busy = now - _busy_at < IDLE
    mem = _mem_available() if mem is None else mem
    room = {(engines.side_of(e.id) or (0, 0))[0] for e in all_.side}
    most = {k: sum(1 for e in all_.side if (engines.side_of(e.id) or (0, 0))[0] == k) for k in room}
    kept = reserved()
    threads = max(1, (cpus or os.cpu_count() or 1) - CPU_KEEP)  # side engines on every card together, one thread each
    for k in sorted(room):
        a = auto.setdefault(k, {"n": 0, "at": 0.0, "was": 0, "free": None, "mem": None, "vram": VRAM_GUESS, "ram": RAM_GUESS})
        card = all_.all[k - 1] if 0 < k <= len(all_.all) else None
        if not busy or (kept and k != kept) or card is None:
            _change(a, 0, now, card, mem)
            continue
        short = mem is not None and mem < RAM_MARGIN or card.free is not None and card.free < MARGIN // 2
        if short and a["n"]:  # the machine or the card short of memory now: fewer at once, without waiting
            over = max(-(-(RAM_MARGIN - mem) // a["ram"]) if mem is not None and mem < RAM_MARGIN else 0,
                       -(-(MARGIN - card.free) // a["vram"]) if card.free is not None and card.free < MARGIN // 2 else 0, 1)
            _change(a, max(0, a["n"] - over), now, card, mem)
            a["was"] = a["n"]  # a cut, not a measure: what one takes is measured on growing only
            continue
        if now - a["at"] < SETTLE or (now - a["at"] < SETTLE_MAX and a["n"] > a["was"] and not _worked(c, k, a)):
            continue  # the last change still settling
        if a["n"] != a["was"] and a["free"] is not None and card.free is not None:  # what the last change cost, per engine
            d = a["n"] - a["was"]
            for key, before, after in (("vram", a["free"], card.free), ("ram", a["mem"], mem)):
                if before is not None and after is not None and (before - after) / d > 256 * (1 << 20):
                    a[key] = (before - after) // d
            a["was"] = a["n"]
        if card.free is None:
            _change(a, max(a["n"], 1), now, card, mem)  # a card that says nothing of its memory: one, as a start
            continue
        keep = MARGIN + (0 if k == kept else (card.peak or 0))  # a card that also makes images keeps room for its next job
        fit = (card.free - keep) // a["vram"]
        if mem is not None:
            fit = min(fit, (mem - RAM_MARGIN) // a["ram"])
        others = sum(b["n"] for j, b in auto.items() if j != k)
        top = min(most[k], threads - others)
        _change(a, max(0, min(top, a["n"] + max(-a["n"], min(int(fit), STEP)))), now, card, mem)
    return {k: a["n"] for k, a in auto.items()}


def _worked(c, card: int, a: dict) -> bool:
    """Has each side engine started by the last change finished a job since?"""
    new = [f"side-{card}-{n}" for n in range(a["was"] + 1, a["n"] + 1)]
    done = c.execute(f"SELECT COUNT(DISTINCT engine) FROM queue WHERE engine IN ({','.join('?' * len(new))}) AND finished_at > ?",
                     (*new, a["at"])).fetchone()[0]
    return done >= len(new)


def _change(a: dict, n: int, now: float, card, mem: int | None) -> None:
    if n == a["n"]:
        return
    a.update(was=a["n"], n=n, at=now, free=card.free if card else None, mem=mem)


HEARD_SECONDS = 20.0  # a side engine that answered this recently counts as running


def answering(all_: engines.Engines) -> list[engines.Engine]:
    """Those of them that answer: while any does, the side lane's jobs are theirs alone."""
    now = time.time()
    return [e for e in on(all_) if not e.silent_since and now - e.heard < HEARD_SECONDS]


def look(all_: engines.Engines) -> None:
    """Each side engine meant to run, asked beside the queue when it has not answered for a while, so the cards know
    whether to leave the side lane's jobs to it."""
    now = time.time()
    for e in on(all_):
        if now - e.heard > HEARD_SECONDS / 2 and not e.probing:
            e.probe_at = min(e.probe_at, now)
            engines.probe(e)


def keep(c, all_: engines.Engines) -> None:
    """The builder is asked to run as many per card as wanted: when that changes, and again at most every five
    minutes while some that should run do not answer (from the queue's worker, never from a request)."""
    global _asked, _wanted, _asking
    if not all_.side or all_ is not engines.machine:
        return
    if per_card() is None:
        plan(c, all_)
    want = wanted(all_)
    if _wanted is None and not any(want.values()) and not any(e.heard for e in all_.side):
        _wanted = want  # off, as they were: nothing to ask
        return
    missing = len(answering(all_)) < len(on(all_))
    if _asking or (want == _wanted and not (missing and time.time() - _asked > 300)):
        return
    _asked, _asking = time.time(), True

    def ask() -> None:
        global _wanted, _asking
        from . import manager
        try:
            manager.side(want)
            _wanted = want
        except manager.ManagerError as e:
            log.warning("side engines: %s", e)
        finally:
            _asking = False
    threading.Thread(target=ask, daemon=True, name="side-engines").start()
