"""Room on the disks for what jobs make. While the disk of the output or of ComfyShelf's data has less free than the
setting keeps, the queue hands out no job (jobqueue.on_hold): a full disk fails every job of a long queue, one after the
other, in minutes. The queue goes on by itself once there is room.

Read from what disks.py last saw (background/machine.py reads the disks every few seconds), so nothing here waits for
a disk. A job that runs out of space all the same goes back in line (jobqueue): it was not the job's fault."""
from __future__ import annotations

import re

from . import disks, events, prefs

GB = 10 ** 9
LIFT = 0.25  # GB more than what is kept before the queue goes on, so that it does not stop and go at the limit
NEEDED = ("Output", "ComfyShelf data", disks.SYSTEM)  # what a job writes to, as disks.py names it (a full disk of models stops no job)
NAMES = {"Output": "the output folder", "ComfyShelf data": "ComfyShelf's data", disks.SYSTEM: "the system (where Docker keeps the engines)"}
# how Python, PIL, FFmpeg, safetensors and SQLite say it. (30: a disk the system made read-only, after an error on it)
_ERROR = re.compile(r"no space left on device|\berrno 28\b|os error 28\b|disk quota exceeded|\berrno 122\b|read-only file system|\berrno 30\b|database or disk is full", re.I)
UNKNOWN = ("The engine could not save a file because its disk is full or cannot be written. The queue was paused, and the job is first in line. "
           "Free some space, then resume the queue.")

_held: str | None = None


def no_space(error: str | None) -> bool:
    """Does an error say a file could not be written for want of space?"""
    return bool(error and _ERROR.search(error))


def _low(more: float) -> dict | None:
    keep = (float(prefs.now().comfy.disk.keep_free) + more) * GB
    return next((d for d in disks.last or [] if any(h in NEEDED for h in d["holds"]) and d["free"] < max(keep, 0.05 * GB)), None)


def look() -> str | None:
    """Whether the queue is held now, from the disks as last read; said (queue.held) when that changed."""
    global _held
    was, d = _held, _low(LIFT if _held else 0)
    if d is None:
        _held = None
    else:
        what = " and ".join(NAMES[h] for h in d["holds"] if h in NAMES)
        _held = (f"The disk with {what} is almost full: {d['free'] / GB:.1f} GB free. No job starts until "
                 f"{prefs.now().comfy.disk.keep_free + LIFT:g} GB are free. The limit is in Settings.")
    if (was is None) != (_held is None):
        events.emit("queue.held", why=_held)
        if _held is None:
            from . import jobqueue
            jobqueue.wake()
    return _held


def short() -> str | None:
    """Why no job may start now, in a sentence; None when there is room."""
    return _held


def looked_again() -> str | None:
    """short(), with the disks read now: after a job could not save."""
    disks.read()
    return look()
