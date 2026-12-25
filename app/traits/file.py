"""What is in the file itself (told.py): it wins over its name and folder, which anyone can change."""
from __future__ import annotations

import functools

from .. import signatures, told
from ._base import Source


class File(Source):
    rank = 20

    @functools.cached_property
    def _known(self) -> dict[str, tuple[str, str | None]]:
        return told.known(self.c) if self.c is not None else {}

    def family(self, file):
        x = self._known.get(file.replace("\\", "/"))
        return (x[0], "file") if x else None

    def starts(self, file):
        starts = self._known.get(file.replace("\\", "/"), ("", None))[1]
        return (None if starts == signatures.ANY else starts, "file") if starts else None


SOURCE = File
