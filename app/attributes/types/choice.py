"""One of a fixed list (choices)."""
from .. import Type
from .text import by_name


def one_of(a, v):
    choices = a.options.get("choices") or {}
    v = str(v).strip()
    if not v:
        return None
    if v not in choices:
        raise ValueError(f"{a.label} must be one of {', '.join(choices)}.")
    return v


TYPE = Type("choice", "Choice", "text", needs=("choices",), sort=by_name, clean=one_of, definable=True, settings=("choices",))
