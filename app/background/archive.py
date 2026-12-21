"""The model archive's moves (app/archive.py), one at a time: woken when one is asked for, else every half minute
(the archive's drive may have been mounted since). A new archive folder in Settings is shown at once and asked for
in the next round, not after the minute between tries."""
from .. import archive, events, prefs
from ..workers import Loop

worker = Loop("archive", 30.0, archive.work)


def _folder_set(_) -> None:
    archive._folder_asked[:] = [None, 0.0]
    events.emit("archive.changed", None)
    worker.wake()


prefs.on("models.archive.folder", _folder_set)
