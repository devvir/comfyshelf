"""What runs in the background while the server does: one module per worker, each with a `worker` (app/workers.py:
a Loop, a Process, or anything with start, stop and status). app.web starts every module here, so a worker is added
by adding its file, nothing else."""
from __future__ import annotations

import importlib
import pkgutil


def all_workers() -> list:
    mods = [importlib.import_module(f"{__name__}.{m.name}") for m in pkgutil.iter_modules(__path__) if not m.name.startswith("_")]
    return [m.worker for m in mods if hasattr(m, "worker")]
