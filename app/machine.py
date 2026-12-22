"""How busy the machine is: its processors and its memory, as Linux says (/proc). ComfyShelf's own container sees
the whole machine's there. Elsewhere nothing is known, and nothing is guessed."""
from __future__ import annotations

_before: tuple[int, int] | None = None  # (busy, all) processor time at the last read
last: dict | None = None  # what the last read said: a page opened between two reads shows it at once


def _cpu() -> float | None:
    """The share of the processors' time spent working since the last read, 0-100 (None at the first read)."""
    global _before
    try:
        with open("/proc/stat") as f:
            t = [int(x) for x in f.readline().split()[1:]]
    except (OSError, ValueError):
        return None
    now = (sum(t) - t[3] - (t[4] if len(t) > 4 else 0), sum(t))  # all but idle and waiting on a disk
    was, _before = _before, now
    if not was or now[1] <= was[1]:
        return None
    return round(100 * (now[0] - was[0]) / (now[1] - was[1]), 1)


def _memory() -> dict:
    """Bytes of memory and swap, used and in all. Used: what cannot be had back (files kept in memory are not)."""
    v: dict[str, int] = {}
    try:
        with open("/proc/meminfo") as f:
            for line in f:
                k, _, rest = line.partition(":")
                if k in ("MemTotal", "MemAvailable", "SwapTotal", "SwapFree"):
                    v[k] = int(rest.split()[0]) * 1024
    except (OSError, ValueError):
        return {}
    if "MemTotal" not in v or "MemAvailable" not in v:
        return {}
    return {"ram_used": v["MemTotal"] - v["MemAvailable"], "ram_total": v["MemTotal"],
            "swap_used": v.get("SwapTotal", 0) - v.get("SwapFree", 0), "swap_total": v.get("SwapTotal", 0)}


def read() -> dict | None:
    """{cpu, ram_used, ram_total, swap_used, swap_total}; None where the machine does not say."""
    global last
    m = _memory()
    last = {"cpu": _cpu(), **m} if m else None
    return last
