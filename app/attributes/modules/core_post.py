"""What was done to an image after it was generated. Enhanced: how it was enhanced (face, people, everything; "-upscaled" when it was
upscaled too). It belongs to that image alone, never to its prompt, and it is a fact about how the file was made:
the enhance job gives it (enhance.py), people do not set it. Kept like any attribute's values (storage.py), so it is
a filter, a sort and a compare axis like the rest."""
from .. import Attribute, Hooks, Module, Show
from ..storage import stored

ID = "enhanced"


def _given_by_the_app(a: Attribute) -> Attribute:
    h = stored(a)
    return Attribute(**{**a.__dict__, "hooks": Hooks(**{**h.__dict__, "set": None})})


MODULE = Module("core_post", "Enhanced", builtin=True, attributes=(
    _given_by_the_app(Attribute(ID, "Enhanced", "text", "system", fixed=True, options={"none": "not enhanced", "any": "enhanced, any way"}, show=Show(sidebar=45, panel=True, axis=True))),
))
