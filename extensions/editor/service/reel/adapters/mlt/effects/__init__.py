"""How each effect kind becomes MLT filters. A file per kind defines `KIND` (the domain's kind name) and
`filters(params, piece) -> list[Service]`.

A kind that needs a clip's camera motion measured first also defines `measure(params) -> dict`: the measuring
settings. The renderer measures each clip once per settings, and `piece.motion(settings)` gives the result to
`filters` (None until it is measured)."""
from importlib import import_module
from pkgutil import iter_modules

FILTERS = {}
MEASURES = {}
for _m in iter_modules(__path__):
    _mod = import_module(f"{__name__}.{_m.name}")
    if hasattr(_mod, "KIND") and hasattr(_mod, "filters"):
        FILTERS[_mod.KIND] = _mod.filters
        if hasattr(_mod, "measure"):
            MEASURES[_mod.KIND] = _mod.measure
