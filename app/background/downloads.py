"""Model downloads that were on their way when ComfyShelf stopped (an update, a restart), taken up once it starts:
each goes on from what it had (manager.resume_downloads)."""
from __future__ import annotations

import logging
import threading

from .. import manager

log = logging.getLogger("comfyshelf.downloads")


class Resume:
    name = "downloads"

    def __init__(self) -> None:
        self.resumed: int | None = None
        self.error: str | None = None
        self.running = False  # with the server: alive while it runs (the taking up itself is done in a moment)

    def start(self) -> None:
        self.running = True

        def go():
            try:
                self.resumed = manager.resume_downloads()
            except Exception as e:  # noqa: BLE001 - nothing to take up then; the downloads list says what runs
                log.exception("taking up the downloads")
                self.error = f"{type(e).__name__}: {e}"
        threading.Thread(target=go, name="downloads-resume", daemon=True).start()

    def stop(self) -> None:
        self.running = False

    def status(self) -> dict:
        return {"name": self.name, "kind": "once", "alive": self.running, "error": self.error, "rounds": self.resumed}  # rounds: the downloads taken up


worker = Resume()
