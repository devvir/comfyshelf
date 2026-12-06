"""A string with / between folders; a filter takes everything below the folder picked."""
from .. import Type
from .text import by_name

TYPE = Type("path", "Folder path", "text", sort=by_name)
