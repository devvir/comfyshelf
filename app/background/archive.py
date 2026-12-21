"""The store's moves (app/archive.py), one at a time: woken when one is asked for, else every half minute (a
folder's drive may have been mounted since). A folder or role changed in Settings is shown at once and asked for in
the next round, not after the minute between tries. A new max size is looked at in the next round."""
from .. import archive, events, prefs
from ..workers import Loop

worker = Loop("archive", 30.0, archive.work)


def _folder_set(_) -> None:
    archive._folder_asked[:] = [None, 0.0]
    events.emit("archive.changed", None)
    worker.wake()


def _max_set(_) -> None:
    archive._limit_checked = 0.0
    events.emit("archive.changed", None)
    worker.wake()


prefs.on(("models.folder2.folder", "models.folder2.role", "models.folder3.folder", "models.folder3.role"), _folder_set)
prefs.on(("models.builtin.max_gb", "models.folder2.max_gb", "models.folder3.max_gb", "models.archiving.unused_days"), _max_set)
