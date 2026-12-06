"""Yes or no."""
from .. import Type
from .text import by_name


def yes_or_no(a, v):
    return 1 if v in (True, 1, "1", "yes", "true", "on") else 0


TYPE = Type("flag", "Yes or no", "flag", sort=by_name, clean=yes_or_no, definable=True)
