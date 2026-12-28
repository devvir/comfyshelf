"""What jobs were seen to take: of a card's memory and of the machine's, kept for the set of model files a job loads
and for how much it makes (its size class), so a short video is not held back by what a long one with the same models
took. The queue's dispatch chooses by these (dispatch.py); a job nothing was measured for is worked out from its files
(card.py, ram.py).

A row of `needs` is keyed by the models, one per line, then "@" and the size class where the job's workflow says its
size. Rows without one are from before sizes were kept, and for jobs whose size is not in the workflow (a template
applied to a video: the video says it)."""
from __future__ import annotations

import math
import sqlite3
import time

_FRAMES = ("length", "num_frames", "frames", "frame_count", "video_length")


def key(models: frozenset[str]) -> str:
    """The models alone: what a card holds, and what two jobs share."""
    return "\n".join(sorted(models))


def size_class(graph: dict) -> int | None:
    """How much a job makes, as a class: the largest picture its workflow names (a width and a height on one node)
    times the most frames it names, in megapixels, to the nearest power of two (0: one megapixel; 5: a 480p video of
    81 frames). None: the workflow names no size."""
    area = frames = 0
    for n in graph.values():
        inp = n.get("inputs") or {}
        w, h = inp.get("width"), inp.get("height")
        if isinstance(w, int) and isinstance(h, int) and not isinstance(w, bool) and w > 0 and h > 0:
            area = max(area, w * h * max(1, inp["batch_size"] if isinstance(inp.get("batch_size"), int) else 1))
        for k in _FRAMES:
            if isinstance(inp.get(k), int) and not isinstance(inp[k], bool):
                frames = max(frames, inp[k])
    return round(math.log2(area * max(1, frames) / 2 ** 20)) if area else None


def rows(c: sqlite3.Connection, models: frozenset[str], what: str, table: str = "needs") -> dict:
    """What is kept for these models, by size class (None: without one)."""
    base, out = key(models), {}
    for k, v in c.execute(f"SELECT models, {what} FROM {table} WHERE models = ? OR (models >= ? AND models < ?)", (base, base + "\n@", base + "\n@\uffff")):
        if v:
            tail = k[len(base):]
            if not tail:
                out[None] = v
            elif tail.startswith("\n@") and tail[2:].lstrip("-").isdigit():
                out[int(tail[2:])] = v
    return out


def measured(c: sqlite3.Connection, models: frozenset[str], what: str, cls: int | None = None) -> int | None:
    """What these models were seen to take for a job of this size: of a card's memory ("peak"), or of the machine's
    ("ram"). Not seen at that size: what the nearest larger size took (never less than this one will), else the
    nearest smaller, else what was seen before sizes were kept. None: never seen."""
    return nearest(rows(c, models, what), cls)


def nearest(got: dict, cls: int | None):
    """Of what was kept by size class, what counts for a job of this one: its own, else the nearest larger size's
    (never less than this one will take), else the nearest smaller, else what was kept without a size. A job with no
    size takes the largest. None: nothing kept."""
    if cls is None or cls in got:
        return got.get(cls) or (max(got.values()) if cls is None and got else None)
    sized = sorted(k for k in got if k is not None)
    larger, smaller = [k for k in sized if k > cls], [k for k in sized if k < cls]
    return got[larger[0]] if larger else got[smaller[-1]] if smaller else got.get(None)


def at(models: frozenset[str], cls: int | None) -> str:
    """The key of what is kept for these models at this size class."""
    return key(models) if cls is None else f"{key(models)}\n@{cls}"


def seen(c: sqlite3.Connection, models: frozenset[str], cls: int | None, ram: int) -> None:
    """The machine's memory an engine's process held while running such a job: the last run's figure, not the largest
    ever, so one that was too large (its engine still held another job's models) is put right by the next run."""
    if models and ram > 0:
        c.execute("INSERT INTO needs (models, peak, at, ram) VALUES (?, 0, ?, ?) ON CONFLICT(models) DO UPDATE SET ram = excluded.ram",
                  (at(models, cls), time.time(), int(ram)))


def learned(c: sqlite3.Connection, models: frozenset[str], cls: int | None, peak: int) -> None:
    """The most of a card's memory such a job took: the largest seen."""
    if models and peak:
        c.execute("INSERT INTO needs (models, peak, at) VALUES (?,?,?) ON CONFLICT(models) DO UPDATE SET peak = MAX(peak, excluded.peak), at = excluded.at",
                  (at(models, cls), int(peak), time.time()))
