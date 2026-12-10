"""How the gallery is sorted: by one attribute, in one direction. Each attribute that can be sorted by says how
(its key hook): an SQL value over an image. Text sorts in natural order (natkey, db.py), numbers as numbers. Images
without a value come last either way, and ties go to the newest first.

A key is written for one direction. An image with several values (tags, LoRAs) takes its lowest value when the
order rises, its highest when it falls: the value at the edge the order starts from."""
from __future__ import annotations

from collections.abc import Callable

DEFAULT = "made"


def text(sql: str) -> str:
    return f"natkey({sql})"


def number(sql: str) -> str:
    return f"CAST({sql} AS REAL)"


def column(col: str, numeric: bool) -> Callable:
    """The key of an attribute kept in a column of images."""
    return lambda a, f, desc: number(col) if numeric else text(col)


def edge(values_from: str, value: str, numeric: bool) -> Callable:
    """The key of an attribute with several values: values_from, a FROM clause over the image's values; value, the
    SQL of one of them."""
    wrap = number if numeric else text
    return lambda a, f, desc: f"(SELECT {'max' if desc else 'min'}({wrap(value)}) {values_from})"


def order(key: str, desc: bool) -> str:
    """NULLS LAST: images without a value last either way, the key worked out once per image (not once more to
    test it for NULL)."""
    d = "DESC" if desc else "ASC"
    return f"{key} {d} NULLS LAST, made_at DESC, id DESC"
