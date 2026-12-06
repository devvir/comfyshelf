"""Whole steps from min to max (stars), shown as stars."""
from .. import Type


def best_first(items: list[dict]) -> list[dict]:
    """The highest first, none (0) last."""
    return sorted(items, key=lambda o: (o["value"] == 0, -o["value"]))


TYPE = Type("rating", "Rating", "number", needs=('min', 'max'), sort=best_first)
