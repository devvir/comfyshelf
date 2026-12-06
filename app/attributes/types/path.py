"""A string with / between folders; a filter takes everything below the folder picked."""
from .. import Type
from .text import by_name


def folders(a, v):
    return "/".join(" ".join(p.split()) for p in str(v).replace("\\", "/").split("/") if p.strip())[:200] or None


TYPE = Type("path", "Folder path", "text", sort=by_name, clean=folders, match="prefix", definable=True)
