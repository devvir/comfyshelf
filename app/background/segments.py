"""The pieces of a video that were all made, or being joined, when ComfyShelf stopped: joined once it starts
(segments.resume)."""
from __future__ import annotations

import logging

log = logging.getLogger("comfyshelf.segments")


class Resume:
    name = "segments"

    def __init__(self) -> None:
        self.resumed: int | None = None
        self.error: str | None = None
        self.running = False

    def start(self) -> None:
        from .. import db, segments
        self.running = True
        try:
            self.resumed = segments.resume(db.connect())  # (a join runs on a thread of its own: this answers at once)
        except Exception as e:  # noqa: BLE001 - said, and the next start tries again
            log.exception("taking up the videos made in pieces")
            self.error = f"{type(e).__name__}: {e}"

    def stop(self) -> None:
        self.running = False

    def status(self) -> dict:
        return {"name": self.name, "kind": "once", "alive": self.running, "error": self.error, "rounds": self.resumed}


worker = Resume()
