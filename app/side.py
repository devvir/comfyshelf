"""The side engines: small engines beside each card's, for quick jobs that must not wait behind a long one, nor hold
one up (an Inspect run of Counts alone). ./shelf writes up to eight per card (side-CARD-NUMBER), under a profile of
their own; the builder starts as many per card as root's setting says (comfy.side.per_card), and stops the rest.

A job queued with the lane "side" is theirs while any of them runs: the cards' engines pass over it, and a side
engine takes nothing else. With none running, the cards take it as any other job, so nothing waits for an engine
that is off.

Root may also keep one card for Inspect (comfy.side.reserve). While Inspect jobs wait, that card's engine takes only
those (the side lane's too), and the other cards none of them. When none waits, the card takes any job again. A job
it is running when Inspect jobs arrive finishes first."""
from __future__ import annotations

import logging
import threading
import time

from . import engines, prefs

log = logging.getLogger(__name__)

LANE = "side"        # Counts alone: the side engines' while one runs, else the reserved card's, else any card's
INSPECT = "inspect"  # any other Inspect job: the reserved card's while it is reserved, else any card's
_asked = 0.0   # when the builder was last asked to start or stop them
_wanted = -1   # what it was asked for then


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


def per_card() -> int:
    try:
        return int(prefs.now().comfy.side.per_card)
    except Exception:  # noqa: BLE001 - no settings (a test's bare database)
        return 0


def on(all_: engines.Engines) -> list[engines.Engine]:
    """The side engines meant to run now (the first per_card of each card), whether or not they answer yet."""
    n = per_card()
    return [e for e in all_.side if (engines.side_of(e.id) or (0, 99))[1] <= n]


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


def keep(all_: engines.Engines) -> None:
    """The builder is asked to run as many per card as the setting says: when it changes, and again at most every
    five minutes while some that should run do not answer (from the queue's worker, never from a request)."""
    global _asked, _wanted
    if not all_.side or all_ is not engines.machine:
        return
    n = per_card()
    if _wanted < 0 and n == 0 and not any(e.heard for e in all_.side):
        _wanted = 0  # off, as they were: nothing to ask
        return
    missing = len(answering(all_)) < len(on(all_))
    if n == _wanted and not (missing and time.time() - _asked > 300):
        return
    _asked, _wanted = time.time(), n

    def ask() -> None:
        from . import manager
        try:
            manager.side(n)
        except manager.ManagerError as e:
            log.warning("side engines: %s", e)
    threading.Thread(target=ask, daemon=True, name="side-engines").start()
