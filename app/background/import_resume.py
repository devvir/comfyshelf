"""An import that was fetching or merging when ComfyShelf stopped (an update, a restart), taken up once it starts
(importing.resume): the files fetched so far are kept, and merging adds nothing twice."""
from __future__ import annotations

import logging

from .. import importing

log = logging.getLogger("comfyshelf.import")


class Resume:
    name = "import"

    def __init__(self) -> None:
        self.resumed: int | None = None
        self.error: str | None = None
        self.running = False

    def start(self) -> None:
        self.running = True
        try:
            self.resumed = int(importing.resume())  # the import runs on a thread of its own: this answers at once
        except Exception as e:  # noqa: BLE001 - the page says the import stopped, and Import goes on from there
            log.exception("taking up the import")
            self.error = f"{type(e).__name__}: {e}"

    def stop(self) -> None:
        self.running = False

    def status(self) -> dict:
        return {"name": self.name, "kind": "once", "alive": self.running, "error": self.error, "rounds": self.resumed}


worker = Resume()
