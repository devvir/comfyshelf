"""Collection and tags: given by people, on the prompt (every image of it has them) or on an image (its own, over
its prompt's: labels.py). The collection is also where an image's file is filed."""
from __future__ import annotations

from .. import Attribute, Hooks, Module, Param, Show


def _coll_where(attr, f):
    from ... import labels
    colls = f.picked.get(attr.key) or []
    if not colls:
        return None
    w = "(" + " OR ".join(f"({labels.EFF_COLL} = ? OR {labels.EFF_COLL} LIKE ? || '/%')" for _ in colls) + ")"  # with what is below each
    return w, [x for col in colls for x in (col, col)]


def _tags_where(attr, f):
    from ... import labels
    tags = f.picked.get(attr.key) or []
    if not tags:
        return None
    have = f"(SELECT COUNT(DISTINCT lower(j.value)) FROM json_each({labels.EFF_TAGS}) j WHERE lower(j.value) IN ({','.join('?' * len(tags))}))"
    a = [t.lower() for t in tags]
    if f.extra.get("tagmode", "all") == "any":
        return f"{have} >= 1", a
    return f"{have} >= ?", a + [len({t.lower() for t in tags})]


MODULE = Module("core_labels", "Collection and tags", builtin=True, attributes=(
    Attribute("collection", "Collection", "path", "user", on_prompt=True, role="folder", param="coll", options={"default": "default", "open": True},
              show=Show(sidebar=10, menu=10, panel=True, create=True), hooks=Hooks(where=_coll_where)),
    Attribute("tags", "Tags", "labels", "user", many=True, on_prompt=True, param="tag", options={"open": True},
              show=Show(sidebar=20, menu=20, panel=True, create=True), hooks=Hooks(where=_tags_where, params=(Param("tagmode", "all"),))),
))
