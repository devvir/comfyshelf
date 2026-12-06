"""Whole steps from min to max (stars), shown as stars."""
from .. import Type

TYPE = Type("rating", "Rating", "number", needs=('min', 'max'))
