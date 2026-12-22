"""The machine's load (machine.py), read every two seconds and said to the pages while the setting is on: the top
bar shows it without asking."""
from .. import events, machine, prefs, workers

EVERY = 2.0


def _run() -> None:
    if not prefs.now().comfy.machine.load:
        machine.last = None
        return
    was, now = machine.last, machine.read()
    if now and now != was:
        events.emit("machine.load", **now)


worker = workers.Loop("machine", EVERY, _run)
