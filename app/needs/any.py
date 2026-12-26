"""One of several: met as soon as one is. Else the one that lacks least is what is asked for, the first of them."""


def missing(options: list[dict], need: dict) -> list[dict]:
    from . import missing as of
    least: list[dict] | None = None
    for o in options:
        got = of(o)
        if not got:
            return []
        if least is None or len(got) < len(least):
            least = got
    return least or []
