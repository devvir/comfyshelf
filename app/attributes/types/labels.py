"""Strings, several to an image; a filter takes images with all of the picked ones, or any."""
from .. import Type
from .text import by_name

TYPE = Type("labels", "Labels", "text", sort=by_name)
