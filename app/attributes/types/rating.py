"""Whole steps from min to max (stars), shown as stars."""
from .. import Type


def best_first(items: list[dict]) -> list[dict]:
    """The highest first, none (0) last."""
    return sorted(items, key=lambda o: (o["value"] == 0, -o["value"]))


def steps(a, v):
    """A whole number from min to max; 0 or nothing: no rating."""
    try:
        x = float(v or 0)
    except (TypeError, ValueError):
        raise ValueError(f"{a.label} must be a whole number.") from None
    if not x:
        return None
    lo, hi = a.options.get("min", 1), a.options.get("max", 5)
    if x != int(x) or not lo <= x <= hi:
        raise ValueError(f"{a.label} must be a whole number from {lo} to {hi}.")
    return int(x)


TYPE = Type("rating", "Rating", "number", needs=("min", "max"), sort=best_first, clean=steps, match="number", definable=True, settings=("min", "max"))
