"""Every one of several."""


def missing(needs: list[dict], need: dict) -> list[dict]:
    from . import together
    return together(needs)
