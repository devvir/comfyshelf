"""An image's or a video's name: a friendly one a person gives, shown in place of the file's hash. The hash is still
what the file is known by: several may have the same name, and most have none. Kept like any value people give
(storage.py), so it follows the file wherever it goes. The gallery's search finds a file by any part of it (named)."""
from __future__ import annotations

from .. import Attribute, Module, Show

ID = "name"


def named(like: str) -> tuple[str, list]:
    """SQL over images: those whose name matches this pattern (matching.like). Read from the names, which are few beside
    the images: the cost follows how many were ever given."""
    from ... import users
    return (f"sha256 IN (SELECT target FROM attribute_values WHERE profile = ? AND attr = '{ID}' AND kind = 'image' AND value IS NOT NULL AND fold(value) LIKE ?)",
            [users.profile_id(), like])


def _name() -> Attribute:
    from ..storage import stored
    a = Attribute(ID, "Name", "text", "user", role="name", required=True, options={"none": "no name"}, show=Show(panel=True, sort=20))
    return Attribute(**{**a.__dict__, "hooks": stored(a)})


MODULE = Module("core_name", "Name", (_name(),), builtin=True, required=True)
