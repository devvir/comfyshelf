"""How each effect kind becomes MLT filters. A file per kind defines `KIND` (the domain's kind name) and
`filters(params, piece) -> list[Service]`."""
from importlib import import_module
from pkgutil import iter_modules

FILTERS = {}
for _m in iter_modules(__path__):
    _mod = import_module(f"{__name__}.{_m.name}")
    if hasattr(_mod, "KIND") and hasattr(_mod, "filters"):
        FILTERS[_mod.KIND] = _mod.filters
