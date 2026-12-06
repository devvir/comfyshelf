"""A number; a filter takes values and ranges (from, to)."""
from .. import Type


def by_value(items: list[dict]) -> list[dict]:
    """Numbers by value; anything else after them."""
    num = lambda o: float(o["value"]) if isinstance(o["value"], (int, float)) or str(o["value"]).replace(".", "", 1).isdigit() else float("inf")
    return sorted(items, key=num)


TYPE = Type("number", "Number", "number", ranged=True, sort=by_value)
