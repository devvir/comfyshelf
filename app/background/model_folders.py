"""Models into their family's folder, once ComfyShelf starts (model_folders.tidy): a model directly in checkpoints/,
loras/... whose family is known goes into checkpoints/SDXL/, loras/Flux/..."""
from __future__ import annotations

import logging
import threading

from .. import db, manager, model_folders

log = logging.getLogger("comfyshelf.models")


class Tidy:
    name = "model folders"

    def __init__(self) -> None:
        self.moved: int | None = None
        self.error: str | None = None
        self.running = False

    def start(self) -> None:
        self.running = True

        def go():
            try:
                self.moved = db.owned(model_folders.tidy)(manager._models_root())  # nothing it wrote is left unsaved, or holds the database
                if self.moved:
                    manager._engines_look_again()  # the engines list the files where they are now
            except Exception as e:  # noqa: BLE001 - the files stay where they are; the workers list says why
                log.exception("putting models into their family's folder")
                self.error = f"{type(e).__name__}: {e}"
        threading.Thread(target=go, name="model-folders", daemon=True).start()

    def stop(self) -> None:
        self.running = False

    def status(self) -> dict:
        return {"name": self.name, "kind": "once", "alive": self.running, "error": self.error, "rounds": self.moved}  # rounds: the files moved


worker = Tidy()
