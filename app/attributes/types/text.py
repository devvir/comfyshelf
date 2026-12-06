"""One string, from a vocabulary that grows as values are given; picked by searching."""
from .. import Type


def by_name(items: list[dict]) -> list[dict]:
    """A-Z by what is shown (numbers in names as numbers); "none" first."""
    from ...comfymeta import natural
    return sorted(items, key=lambda o: (o["value"] != "(none)", natural(str(o.get("label") or o["value"]))))


TYPE = Type("text", "Text", "text", sort=by_name)
