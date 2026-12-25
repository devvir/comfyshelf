"""The family a file's path tells: a folder that names one, else the file's name (families.guess)."""
from __future__ import annotations

from .. import families
from ._base import Source


class Path(Source):
    rank = 40

    def family(self, file):
        family, how = families.guess(file)
        return (family, how) if family else None


SOURCE = Path
