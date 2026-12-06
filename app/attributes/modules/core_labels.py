"""Collection and tags: given by people, on the prompt (every image of it has them) or on an image (its own, over
its prompt's). The collection is also where an image's file is filed."""
from .. import Attribute, Module, Show

MODULE = Module("core_labels", "Collection and tags", builtin=True, attributes=(
    Attribute("collection", "Collection", "path", "user", on_prompt=True, role="folder", param="coll", options={"default": "default", "open": True},
              show=Show(sidebar=10, menu=10, panel=True, create=True)),
    Attribute("tags", "Tags", "labels", "user", many=True, on_prompt=True, param="tag", options={"open": True},
              show=Show(sidebar=20, menu=20, panel=True, create=True)),
))
