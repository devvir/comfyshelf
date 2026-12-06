"""Collection and tags: given by people, on the prompt (every image of it has them) or on an image (its own, over
its prompt's: labels.py). The collection is also where an image's file is filed."""
from __future__ import annotations

from .. import Attribute, Hooks, Module, Param, Show
from ..columns import listed, searched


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


def _collections(attr, c, extra):
    from ... import labels
    return [{"value": r["name"], "count": r["n"], "label": None} for r in labels.overview(c, limit=None)["collections"]]


def _tags(attr, c, extra):
    from ... import labels
    return [{"value": r["name"], "count": r["n"], "label": None} for r in labels.overview(c, limit=None)["tags"]]


def _read_coll(attr, r):
    return {"value": r["collection"], "own": bool(r["own_collection"])} if "collection" in r.keys() else None


def _read_tags(attr, r):
    import json
    return {"value": json.loads(r["tags"] or "[]"), "own": bool(r["own_tags"])} if "tags" in r.keys() else None


def _setter(field: str):
    def run(attr, c, to: dict, value, inherit: bool):
        from ... import labels
        given = {field: value} if not inherit else {}
        labels.apply(c, to.get("prompts", []), to.get("images", []), to.get("jobs", []), given.get("collection", ...), given.get("tags", ...),
                     (field,) if inherit else ())
    return run


def _as_given(items: list[dict]) -> list[dict]:
    return items  # tags: the most recently used first, as overview() gives them


MODULE = Module("core_labels", "Collection and tags", builtin=True, attributes=(
    Attribute("collection", "Collection", "path", "user", on_prompt=True, role="folder", param="coll", options={"default": "default", "open": True},
              show=Show(sidebar=10, menu=10, panel=True, create=True), hooks=Hooks(where=_coll_where, facet=listed(), values=searched(_collections), read=_read_coll, set=_setter("collection"))),
    Attribute("tags", "Tags", "labels", "user", many=True, on_prompt=True, param="tag", options={"open": True},
              show=Show(sidebar=20, menu=20, panel=True, create=True), hooks=Hooks(where=_tags_where, facet=listed(), values=searched(_tags), sort=_as_given, read=_read_tags, set=_setter("tags"),
                          params=(Param("tagmode", "all"),))),
))
