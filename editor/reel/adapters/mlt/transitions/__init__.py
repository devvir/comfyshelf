"""How each transition kind is made in MLT. A file per kind defines `KIND` and
`build(length, lumas) -> (transitions, filters)`: the video transitions between the two clips inside the transition's
own small tractor, and filters on that tractor. The sound always crossfades."""
from importlib import import_module
from pkgutil import iter_modules

BUILDERS = {}
for _m in iter_modules(__path__):
    _mod = import_module(f"{__name__}.{_m.name}")
    if hasattr(_mod, "KIND") and hasattr(_mod, "build"):
        BUILDERS[_mod.KIND] = _mod.build
