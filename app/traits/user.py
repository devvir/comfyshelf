"""What the user said a model is, in Library > Models: it wins over everything else."""
from __future__ import annotations

import functools
import sqlite3

from .. import converting, db
from ._base import Source, only_one

FAMILY = "family:"  # settings key prefixes, each followed by the file: the family it is...
MAKES = "makes:"    # ...and the kinds it makes, comma-separated


def _said(c: sqlite3.Connection | None, prefix: str) -> dict[str, str]:
    if c is None:
        return {}
    return {r["key"][len(prefix):]: r["value"] for r in c.execute("SELECT key, value FROM settings WHERE key LIKE ?", (prefix + "%",))}


def _say(c: sqlite3.Connection, key: str, value: str | None) -> None:
    if value:
        db.set_setting(c, key, value)
    else:
        c.execute("DELETE FROM settings WHERE key = ?", (key,))
    c.commit()


def families(c: sqlite3.Connection | None) -> dict[str, str]:
    """Every file whose family was set, and that family."""
    return _said(c, FAMILY)


def set_family(c: sqlite3.Connection, file: str, family: str | None) -> None:
    """None: ComfyShelf tells again."""
    _say(c, FAMILY + file, family)


def set_kinds(c: sqlite3.Connection, file: str, kinds: list[str] | None) -> None:
    """None or empty: ComfyShelf tells again."""
    _say(c, MAKES + file, ",".join(k for k in converting.KINDS if k in (kinds or [])))


class User(Source):
    rank = 0

    @functools.cached_property
    def _families(self) -> dict[str, str]:
        return families(self.c)

    @functools.cached_property
    def _kinds(self) -> dict[str, str]:
        return _said(self.c, MAKES)

    def family(self, file):
        return (self._families[file], "set") if file in self._families else None

    def kinds(self, file, family):
        said = [k for k in self._kinds.get(file, "").split(",") if k in converting.KINDS]
        return (said, "set") if said else None

    def starts(self, file):
        said = self.kinds(file, "")
        return (only_one(said[0]), "set") if said else None


SOURCE = User
