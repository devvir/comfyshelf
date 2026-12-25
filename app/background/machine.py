"""The machine's load (machine.py), read every two seconds and said to the pages while the setting is on: the top
bar shows it without asking. The disks ComfyShelf uses (disks.py): read every few seconds (the queue stops while one is almost full: room.py), said when one changed by
more than a little (a file being written changes it all the time)."""
import time

from .. import disks, events, machine, prefs, room, workers

EVERY = 2.0
DISKS_EVERY = 5.0
_disks_at = 0.0


def _shown(ds: list[dict]) -> list[tuple]:
    return [(tuple(d["holds"]), d["total"], round(d["free"] / 2 ** 28)) for d in ds]  # free to a quarter of a GB


def _run() -> None:
    global _disks_at
    if time.monotonic() - _disks_at >= DISKS_EVERY:
        _disks_at = time.monotonic()
        was = disks.last
        now = disks.read()
        if was is None or _shown(was) != _shown(now):
            events.emit("machine.disks", disks=now)
        room.look()
    if not prefs.now().comfy.machine.load:
        machine.last = None
        return
    was, now = machine.last, machine.read()
    if now and now != was:
        events.emit("machine.load", **now)


worker = workers.Loop("machine", EVERY, _run)
