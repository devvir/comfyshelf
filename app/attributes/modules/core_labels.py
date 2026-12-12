"""Collection and tags: given by people, on the prompt (every image of it has them) or on an image (its own, over
its prompt's: labels.py). The collection is also where an image's file is filed."""
from __future__ import annotations

from .. import Attribute, Hooks, Module, Show
from ..columns import listed, searched


def _coll_where(attr, f):
    from ... import labels
    colls = f.picked.get(attr.key) or []
    if not colls:
        return None
    from ..storage import where_path
    w, args = where_path("collection", True, colls)  # with what is below each; found from the collections' side (storage._having)
    if labels.DEFAULT in colls:  # the images with no collection at all are in the default one: asked image by image
        w = f"({w} OR {labels.EFF_COLL} = '{labels.DEFAULT}')"
    return w, args


def _collections(attr, c, extra):
    from ... import labels
    return [{"value": r["name"], "count": r["n"], "label": None, "queued": r.get("queued", 0)} for r in labels.collections(c)]


def _coll_columns(attr):
    from ... import labels
    return f"{labels.EFF_COLL} AS collection, ({labels.OWN_COLL} IS NOT NULL) AS own_collection"


def _read_coll(attr, r):
    return {"value": r["collection"], "own": bool(r["own_collection"])} if "collection" in r.keys() else None


def _setter(field: str):
    def run(attr, c, to: dict, value, inherit: bool):
        from ... import labels
        given = {field: value} if not inherit else {}
        labels.apply(c, to.get("prompts", []), to.get("images", []), to.get("jobs", []), given.get("collection", ...), given.get("tags", ...),
                     (field,) if inherit else ())
    return run


def labels_clean(v):
    from ... import labels
    return labels.clean_collection(v if isinstance(v, str) else None)


def _coll_key(attr, f, desc):
    """An image's collection: its own, else its prompt's (the default collection when neither has one)."""
    from .. import sorting
    from ..storage import first
    return sorting.text(f"coalesce({first('collection', True)}, 'default')")


def _tags(a: Attribute) -> Attribute:
    """Kept like any attribute people give (storage.py); set through labels.py (the prompt's, an image's own)."""
    from ... import labels
    from ..storage import stored
    h = stored(a, clean=labels.clean_tags, all_param="tagmode")
    return Attribute(**{**a.__dict__, "hooks": Hooks(**{**h.__dict__, "sort": _as_given, "set": _setter("tags")})})


def _as_given(items: list[dict]) -> list[dict]:
    return items  # tags: the most recently used first, as overview() gives them


MODULE = Module("core_labels", "Collection and tags", builtin=True, required=True, attributes=(
    Attribute("collection", "Collection", "path", "user", on_prompt=True, role="folder", required=True, param="coll", options={"default": "default", "open": True},
              show=Show(sidebar=10, panel=True, create=True, sort=30), hooks=Hooks(where=_coll_where, facet=listed(), values=searched(_collections), read=_read_coll, columns=_coll_columns, set=_setter("collection"),
                          clean=lambda v: [x for x in [labels_clean(v)] if x], key=_coll_key)),
    _tags(Attribute("tags", "Tags", "labels", "user", many=True, on_prompt=True, param="tag", options={"open": True},
                    show=Show(sidebar=20, panel=True, create=True))),
))
