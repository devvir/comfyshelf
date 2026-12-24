"""A file written whole or not at all, by any number of writers at once.

Written under a name of the writer's own and then renamed over the file. Under one shared name (file.part), two
writers of the same file at the same moment took each other's: the first renamed it away, and the second failed with
"no such file" though nothing was wrong (seen as jobs failing with their picture "gone from the library", when two
engines were handed the same picture at once)."""
from __future__ import annotations

import os
import threading
from pathlib import Path


def write(path: Path, data: bytes | str, mode: int | None = None) -> None:
    """data as the file path: complete, or the file as it was. mode: the file's permissions, set before it is there."""
    path = Path(path)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.{threading.get_ident()}.part")
    try:
        if isinstance(data, str):
            tmp.write_text(data, encoding="utf-8")
        else:
            tmp.write_bytes(data)
        if mode is not None:
            os.chmod(tmp, mode)
        os.replace(tmp, path)
    finally:
        try:
            tmp.unlink()
        except OSError:
            pass  # renamed away: the file is written
