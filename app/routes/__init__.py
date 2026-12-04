"""The API's routes: one module per area, each with a `router`. app.web includes every module here, so an area
is added by adding its file, nothing else."""
from __future__ import annotations

import importlib
import pkgutil


def all_routers() -> list:
    mods = [importlib.import_module(f"{__name__}.{m.name}") for m in pkgutil.iter_modules(__path__) if not m.name.startswith("_")]
    return [m.router for m in mods if hasattr(m, "router")]
