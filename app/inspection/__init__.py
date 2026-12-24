"""Inspect: checkers that look for flaws in generated images (a hand with six fingers, a shadow on the wrong side),
run on one image, the selection, or the whole gallery, as jobs in the engine's queue.

A checker is one file in checkers/ with a CHECKER; nothing else changes when one is added. A checker says what it
finds, what hardware it needs, which model files it uses, the engine nodes of its job, and how to read what those
nodes answered (flaws.py has the flaws every checker answers in). The engine says what hardware it has (its
/system_stats), so each checker is offered, or shown with why it cannot run and what is lost without it; the best of
those that can run are picked by default.
"""
from __future__ import annotations

import importlib
import pkgutil
from dataclasses import dataclass, field
from typing import Callable

GB = 1024 ** 3


@dataclass(frozen=True)
class File:
    """One file of a model, pinned to a revision: where it comes from, and its size in bytes."""
    url: str
    name: str
    size: int = 0


@dataclass(frozen=True)
class Model:
    """A model a checker uses: a folder of files (a vision model) or one file (a detector), in the engine's models
    folder. Downloaded on request, through the downloads list."""
    id: str
    label: str
    folder: str                  # under the models folder: LLM/MagicAssessor-7B, ultralytics/bbox
    files: tuple[File, ...]
    page: str = ""               # where to read about it
    licence: str = ""
    gpu_gb: float = 0            # the GPU memory it takes, when it differs from its checker's

    @property
    def size(self) -> int:
        return sum(f.size for f in self.files)


@dataclass(frozen=True)
class Needs:
    """What a checker needs to run well. gpu_gb: the GPU memory it takes (0: none worth naming). cpu: how it does on a
    processor: "fine", "slow" (runs, minutes per image: only when root allows slow checkers), or "no"."""
    gpu_gb: float = 0
    cpu: str = "fine"


@dataclass(frozen=True)
class Option:
    """A setting of a checker that the window and Tools > Inspect show: a choice, a number or a text."""
    id: str
    label: str
    kind: str                    # choice, number, text, toggle
    default: object = None
    choices: tuple[tuple[str, str], ...] = ()   # (value, label)
    min: float | None = None
    max: float | None = None
    step: float | None = None
    hint: str = ""
    tip: str = ""                # what it does, in a sentence or two: on its label


FAILED = "failed"  # a checker's verdict when it could not look at an image: not a result, and run again next time


@dataclass(frozen=True)
class Result:
    """What a checker found in one image: flagged or clean (or skipped: it did not look), the flaws (flaws.py ids),
    and what it said, for the side panel."""
    verdict: str                 # clean, flagged, skipped, failed (FAILED: it could not look, and says why in text)
    flaws: tuple[str, ...] = ()
    text: str = ""


@dataclass(frozen=True)
class Checker:
    id: str
    label: str
    finds: str                   # a few words: what it finds ("every kind of flaw", "extra hands and faces")
    family: str                  # vision (a model that looks and says), counts, detector: one of each family is picked by default
    rank: int                    # best first, within its family
    needs: Needs = Needs()
    models: tuple[Model, ...] = ()   # the models it can use; the first is its default
    options: tuple[Option, ...] = ()
    lost: str = ""               # a sentence: what is lost when it cannot run
    unavailable: str = ""        # a sentence: why ComfyShelf cannot run it at all (it is listed, to say so); "" when it can
    nodes: tuple[str, ...] = ()  # the engine nodes its job uses (a missing one means the engine needs rebuilding)
    # build(graph, image node id, model folder, options, device, gate) -> the id of its output node
    build: Callable | None = field(default=None, compare=False)
    # read(answer, options) -> Result, from what its output node answered
    read: Callable | None = field(default=None, compare=False)
    gates: bool = False          # it can skip images without people (needs the counts checker's detector)
    # a checker with hardware of its own (a container of its own): fits(hw, slow_ok) -> {ok, device, slow, why}, in place
    # of needs; install() -> {state: off, installing, on, failed; error}, and switch(on) installs or stops it (root)
    fits: Callable | None = field(default=None, compare=False)
    install: Callable | None = field(default=None, compare=False)
    switch: Callable | None = field(default=None, compare=False)


def _load() -> list[Checker]:
    from . import checkers
    mods = [importlib.import_module(f"{checkers.__name__}.{m.name}") for m in pkgutil.iter_modules(checkers.__path__) if not m.name.startswith("_")]
    return sorted((m.CHECKER for m in mods if hasattr(m, "CHECKER")), key=lambda c: (c.unavailable != "", c.family, c.rank, c.id))


ALL: list[Checker] = _load()
BY_ID = {c.id: c for c in ALL}
