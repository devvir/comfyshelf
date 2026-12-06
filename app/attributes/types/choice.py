"""One of a fixed list (choices)."""
from .. import Type

TYPE = Type("choice", "Choice", "text", needs=('choices',))
