"""The family the images made with a model say it is (the most common one), for a file whose path tells nothing."""
from __future__ import annotations

import functools
import time

from .. import db
from ._base import Source

KEEP = 10.0  # seconds: a batch of a thousand images asks a few thousand times
_kept: tuple[float, object, dict[str, str]] = (0.0, None, {})  # when read, from which database, what


def families(c) -> dict[str, str]:
    """Model file -> family, from the library."""
    global _kept
    at, path, out = _kept
    if path == db._path and time.time() - at < KEEP:
        return out
    out = {}
    for r in c.execute("""SELECT model_file, family FROM images WHERE model_file IS NOT NULL AND family IS NOT NULL
                          GROUP BY model_file, family ORDER BY COUNT(*)"""):
        out[r["model_file"]] = r["family"]
    _kept = (time.time(), db._path, out)
    return out


class Images(Source):
    rank = 60

    @functools.cached_property
    def _families(self) -> dict[str, str]:
        return families(self.c) if self.c is not None else {}

    def family(self, file):
        return (self._families[file], "images") if file in self._families else None


SOURCE = Images
