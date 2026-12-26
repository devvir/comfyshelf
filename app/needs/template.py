"""All that a template's jobs use, with its settings as given: its model files and nodes."""
from ..routes import applying


def missing(path: str, need: dict) -> list[dict]:
    return applying.lacks(path, need.get("values") or {})
