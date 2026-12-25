"""For a module's server.py: an attribute kept like any people give (storage.py), its values cleaned and matched as
its type says, in one call. A module that needs more writes its own hooks (app/attributes/__init__.py: Hooks)."""
from __future__ import annotations

from . import Attribute, Show


def attribute(id: str, label: str, type: str, many: bool = False, on_prompt: bool = False, options: dict | None = None,
              show: Show = Show(sidebar=1000, panel=True), clean=None, compute=None, kinds: tuple[str, ...] = ()) -> Attribute:
    """An attribute people give, kept in attribute_values: filtered, listed, read and set like the app's own.
    clean(value) -> the values to keep, in place of its type's cleaning (a ValueError says why one cannot be).
    compute(attr, image) -> a value worked out for a new image that has none (image: its row's values, and "meta",
    what its file says: positive, negative, model, loras...)."""
    from . import Hooks, storage
    a = Attribute(id, label, type, "user", many=many or type == "labels", on_prompt=on_prompt, options=options or {}, show=show, kinds=kinds)
    h = storage.stored(a, clean)
    return Attribute(**{**a.__dict__, "hooks": Hooks(**{**h.__dict__, "compute": compute}) if compute else h})
