"""One of a fixed list (choices)."""
from .. import Type
from .text import by_name

TYPE = Type("choice", "Choice", "text", needs=('choices',), sort=by_name)
