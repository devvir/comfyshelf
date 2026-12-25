"""What a source of traits is: something that can say what a model file is."""
from __future__ import annotations

import sqlite3


class Source:
    """One place that knows something about model files. Each says what it knows and how it was told, as (value, how),
    or None where it does not know: the next source is asked. how is what the Library shows beside the value."""
    rank = 50  # the lowest is asked first, and the first that knows wins

    def __init__(self, c: sqlite3.Connection | None):
        """c: the database, or None (a source that needs one then knows nothing)."""
        self.c = c

    def family(self, file: str) -> tuple[str, str] | None:
        return None

    def kinds(self, file: str, family: str) -> tuple[list[str], str] | None:
        """What it makes, in the usual order (converting.KINDS). family: the file's, "" when nobody can tell."""
        return None

    def starts(self, file: str) -> tuple[str | None, str] | None:
        """What a video model can start from, where it can only do one: "t2v" (text) or "i2v" (a picture); (None, how)
        for one that takes either. Only what limits the model: a template made for it shows a use of it, not its limits."""
        return None


def only_one(kinds) -> str | None:
    """Of t2v and i2v, the one among these kinds; None for both or neither."""
    said = [k for k in ("t2v", "i2v") if k in kinds]
    return said[0] if len(said) == 1 else None
