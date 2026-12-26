"""The video models a movie can be made with. Each is a file here with a MAKER: which templates make a scene, how long
one can be, whether it cuts between shots and speaks, what the writer is told of it, and how it is told a scene (say).
A script is the same for all of them. A new model is a new file."""
from __future__ import annotations

import functools
import importlib
import math
import pkgutil
from collections.abc import Callable
from dataclasses import dataclass, replace

from .. import script

SHELF = "local:shelf/Video/{}.json"


@dataclass(frozen=True)
class Way:
    """One of the ways a model makes scenes (its 20 steps, its 8): a template for each thing a scene can start from."""
    label: str
    refs: str | None = None     # from the pictures of who is in it
    words: str | None = None    # from words alone
    still: str | None = None    # from its first picture

    @property
    def path(self) -> str:
        """What it is known by: a movie keeps it."""
        return self.refs or self.words or self.still or ""


def way(label: str, refs: str | None = None, words: str | None = None, still: str | None = None) -> Way:
    return Way(label, *(SHELF.format(x) if x else None for x in (refs, words, still)))


@dataclass(frozen=True)
class Maker:
    id: str
    label: str
    order: int
    tip: str                    # for whoever chooses it
    ways: tuple[Way, ...]
    say: Callable[[script.Reading, str], str]  # (scene, how: refs, words or still) -> what the model reads
    least: float = script.MIN   # seconds of a scene
    best: float = script.MAX    # what it was made for
    most: float = script.MOST
    shots: int | None = None    # the most shots a scene can have; none: no limit
    speaks: bool = True         # it makes the sound, and what is said
    guide: str = ""             # what the writer is told of it
    seconds: Callable[[float], dict] = staticmethod(lambda s: {"Seconds": s})  # a length, as its templates take it


@functools.cache
def makers() -> dict[str, Maker]:
    found = [importlib.import_module(f"{__name__}.{m.name}").MAKER for m in pkgutil.iter_modules(__path__) if not m.name.startswith("_")]
    return {m.id: m for m in sorted(found, key=lambda m: m.order)}


def of(path: str) -> tuple[Maker, Way]:
    """The model and the way a movie is made with. A template of somebody's own that makes scenes is told as MiniMax H3's."""
    for m in makers().values():
        for w in m.ways:
            if path in (w.path, w.refs):
                return m, w
    h3 = makers()["h3"]
    return h3, (Way("Yours", refs=path) if path else h3.ways[0])


def with_(w: Way, chosen: dict) -> Way:
    """The way with the templates a movie chose in place of its own."""
    return replace(w, **{k: v for k in ("refs", "words", "still") if (v := chosen.get(k))})


def start(maker: Maker, w: Way, scene: dict, pictures: list) -> str:
    """What a scene is made from: its first picture when it has one, the pictures of who is in it, or words."""
    if scene.get("still") and w.still:
        return "still"
    return "refs" if w.refs and (pictures or not w.words) else "words"


def whole(s: float) -> dict:
    """Seconds, for a template that takes whole ones."""
    return {"Seconds": math.ceil(s)}
