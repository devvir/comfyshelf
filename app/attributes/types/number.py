"""A number; a filter takes values and ranges (from, to)."""
import math

from .. import Type


def by_value(items: list[dict]) -> list[dict]:
    """Numbers by value; anything else after them."""
    num = lambda o: float(o["value"]) if isinstance(o["value"], (int, float)) or str(o["value"]).replace(".", "", 1).isdigit() else float("inf")
    return sorted(items, key=num)


def bounds(a) -> str:
    lo, hi = a.options.get("min"), a.options.get("max")
    return f"from {lo:g} to {hi:g}" if lo is not None and hi is not None else f"at least {lo:g}" if lo is not None else f"at most {hi:g}" if hi is not None else ""


def a_number(a, v):
    if v in (None, ""):
        return None
    try:
        x = float(v)
    except (TypeError, ValueError):
        raise ValueError(f"{a.label} must be a number.") from None
    lo, hi = a.options.get("min"), a.options.get("max")
    if not math.isfinite(x) or (lo is not None and x < lo) or (hi is not None and x > hi):
        raise ValueError(f"{a.label} must be a number {bounds(a)}.".replace(" .", "."))
    return int(x) if x == int(x) else x


TYPE = Type("number", "Number", "number", ranged=True, sort=by_value, clean=a_number, match="number", definable=True, settings=("min", "max"))
