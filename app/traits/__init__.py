"""What a model file is: its family, what it makes, which of a pair it is. The one answer: whatever needs to know asks
here, and never tells it from the file's name itself.

    traits.of(c, file).family

or, for many files at once, a Book, which reads what it needs once:

    book = traits.Book(c)
    [f for f in files if book.of(f).family == "wan"]

What is known comes from sources, one file each in this folder, found by name (_base.py says what one is). They are
asked in order of rank and the first that knows wins: what the user said, then the file's path, then the images made
with it. A new source is a new file."""
from __future__ import annotations

import functools
import importlib
import pkgutil
import re
import sqlite3
from dataclasses import dataclass

from .. import families
from ._base import Source

NOT_A_MODEL = "none"  # the family of a file the user said is not a model to generate with (a detector in diffusion_models...)


@dataclass(frozen=True)
class Traits:
    file: str
    family: str = ""               # "": nobody can tell
    family_from: str | None = None  # how it was told: set, folder, name, images
    kinds: tuple[str, ...] = ()    # what it makes: t2i, i2i, t2v, i2v, v2v
    kinds_from: str | None = None  # how: set, template, name, family (everything its family makes: nothing says more)
    starts_from: str | None = None  # a video model that can only start from text (t2v) or a picture (i2v). None: either, or nobody can tell
    half: str | None = None        # of a Wan 2.2 pair: high or low noise. None: a model on its own


@functools.cache
def _sources() -> list[type[Source]]:
    found = [importlib.import_module(f"{__name__}.{m.name}").SOURCE for m in pkgutil.iter_modules(__path__) if not m.name.startswith("_")]
    return sorted(found, key=lambda s: (s.rank, s.__name__))


class Book:
    """The traits of the files asked for, for as long as one piece of work takes: what the sources read is read once."""

    def __init__(self, c: sqlite3.Connection | None):
        self._from = [s(c) for s in _sources()]
        self._families: dict[str, tuple[str, str | None]] = {}
        self._known: dict[str, Traits] = {}

    def family(self, file: str) -> tuple[str, str | None]:
        """(a file's family, how it was told), without working out the rest."""
        if file not in self._families:
            self._families[file] = next((x for s in self._from if (x := s.family(file))), ("", None))
        return self._families[file]

    def of(self, file: str | None) -> Traits:
        file = file or ""
        if file not in self._known:
            family, how = self.family(file)
            kinds, kinds_how = next((x for s in self._from if (x := s.kinds(file, family))), ([], None))
            starts, _how = next((x for s in self._from if (x := s.starts(file))), (None, None))
            self._known[file] = Traits(file, family, how, tuple(kinds), kinds_how, starts, families.noise_role(file))
        return self._known[file]

    def recipes(self, file: str | None, family: str, names: list[str]) -> list[str]:
        """Names of a family's recipes, those made for this model first (Flux schnell's, Z-Image base's...)."""
        fits = families.FAMILIES[family].fits if family in families.FAMILIES else {}
        base = (file or "").replace("\\", "/").rsplit("/", 1)[-1].lower()
        return sorted(names, key=lambda n: not (n in fits and re.search(fits[n], base)))

    def mismatch(self, model: str | None, workflows: str | None) -> str | None:
        """A warning when a model and a workflow, told by its own model, start from different things."""
        m, w = self.of(model).starts_from, self.of(workflows).starts_from
        if not m or not w or m == w:
            return None
        if m == "t2v":
            return "This model makes videos from text only. This workflow starts from a picture. Pick a model that makes videos from a picture."
        return "This model makes videos from a picture. This workflow starts from text only. Pick a model that makes videos from text."


def of(c: sqlite3.Connection | None, file: str | None) -> Traits:
    """One file's traits."""
    return Book(c).of(file)
