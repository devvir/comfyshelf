"""A file's SHA-256: the one reading of a file to fingerprint it (the library's images, models, imports, exports)."""
from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Callable

CHUNK = 1 << 22  # 4 MB at a time: few reads for a large model, little memory


def of_file(path: str | Path, every: Callable[[int], None] | None = None) -> str:
    """The file's SHA-256, as hex. every(bytes read so far) is called as it goes, for a progress bar."""
    h, done = hashlib.sha256(), 0
    with open(path, "rb") as f:
        while chunk := f.read(CHUNK):
            h.update(chunk)
            if every:
                done += len(chunk)
                every(done)
    return h.hexdigest()
