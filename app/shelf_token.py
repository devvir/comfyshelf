"""The key ComfyShelf's own services ask of every request: the engines, the builder and HADM listen on this
machine only, but any user or program on it reaches their ports (the builder runs Docker: root on this machine).
./shelf makes it once, in .env (readable by its owner only); compose gives it to each service. Unset (tests, the
API run by hand against a ComfyUI of your own): nothing is sent, and those services ask nothing."""
from __future__ import annotations

import os

HEADER = "X-Shelf-Token"


def headers() -> dict[str, str]:
    """The header to send the engines, the builder and HADM, or none."""
    token = os.environ.get("SHELF_TOKEN", "")
    return {HEADER: token} if token else {}
