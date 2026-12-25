"""The output folder's setting applied (app/output_folder.py): every half minute until what runs is what is set,
and at once when the setting changes."""
from .. import events, output_folder, prefs
from ..workers import Loop

worker = Loop("output-folder", 30.0, output_folder.work)


def _set(_) -> None:
    output_folder.setting.again()
    events.emit("output.changed", None)
    worker.wake()


prefs.on(("library.output.folder",), _set)
