"""The steps of an enhancement, one per file: <id>.py with STEP = Step(...). Adding a step is one new file here (and
its settings in prefs.py, if it has any): enhance.py finds the steps by file name, and the Enhance menu, the window,
Everything and automatic enhancement take them from there.

A step says what it needs from ComfyUI, what its settings are, and how it adds itself to the job's graph. Files whose
name starts with _ are shared code, not steps."""
from __future__ import annotations

import importlib
import pkgutil
from collections.abc import Callable
from dataclasses import dataclass


@dataclass(frozen=True)
class Step:
    id: str
    label: str                 # in the Enhance menu and the window
    order: int                 # when it runs among the others, smallest first
    defaults: Callable         # defaults(settings) -> {denoise, add, scale...}: from gear > Enhance or Auto enhance (prefs)
    check: Callable            # check(client) -> {missing: [{name, url, where, optional?}], <its choices>: [...]}
    choose: Callable           # choose(o, have) -> bool: its files picked into o from what ComfyUI has; False: left out
    apply: Callable            # apply(g, parts, img, size, o, nodes) -> (img, size): its nodes added to the graph
    in_all: bool = True        # part of Everything
    optional_in_all: bool = False  # Everything goes on without it when ComfyUI lacks what it needs
    shown: Callable = lambda: {}   # what the window needs beside its defaults (the scales it offers)
    nodes: tuple[str, ...] = ()    # ComfyUI node definitions its apply reads (for their inputs' defaults)


def all_steps() -> list[Step]:
    """Every step, in the order they run."""
    found = [importlib.import_module(f"{__name__}.{name}").STEP for _f, name, _p in pkgutil.iter_modules(__path__) if not name.startswith("_")]
    return sorted(found, key=lambda s: s.order)
