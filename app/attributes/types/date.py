"""A moment; a filter takes a span of days."""
from .. import Type
from .text import by_name

TYPE = Type("date", "Date", "date", ranged=True, sort=by_name)
