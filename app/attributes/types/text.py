"""One string, from a vocabulary that grows as values are given; picked by searching."""
from .. import Type


def by_name(items: list[dict]) -> list[dict]:
    """A-Z by what is shown (numbers in names as numbers); "none" first."""
    from ...comfymeta import natural
    return sorted(items, key=lambda o: (o["value"] != "(none)", natural(str(o.get("label") or o["value"]))))


def one_line(a, v):
    """A value as given, on one line, at most 120 characters (nothing: no value)."""
    return " ".join(str(v).split())[:120] or None


TYPE = Type("text", "Text", "text", sort=by_name, clean=one_line, definable=True)
