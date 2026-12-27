"""The kinds of file the library holds: a picture, a video, and whatever an extension adds (a 3D model).

A kind is an entry of one list. The core's own two are added to it the way an extension's is (media.py does it),
and nothing in the core asks which kind it is by name: what the library scans, a file's kind, what it carries
and its size, the picture its thumbnail is made from and what a workflow makes are all read from the entry.

An extension adds kinds with a KINDS list in its server code. On the page, how a kind is named and shown is added the
same way (the `kinds` list of its page code: web/src/lib/kinds.ts)."""
from __future__ import annotations

import contextlib
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT = "images"


@dataclass(frozen=True)
class Kind:
    id: str                      # images.kind, and the gallery's filter: "videos"
    label: str                   # in the gallery's switch: "Videos"
    one: str                     # one of them, in a sentence: "video"
    ext: tuple[str, ...]         # the files that are of it, by their ending, in lower case: (".mp4", ".webm")
    out: frozenset = frozenset() # the nodes that save one: what a workflow makes is read from these
    # (what the file carries, by name: prompt, workflow...; its width; its height). OSError: it cannot be read
    info: Callable[[Path], tuple[dict[str, str], int, int]] | None = None
    # the file as a picture, to make its thumbnail from: a context manager that gives a PIL image. at: how far into
    # it, 0 to 1, where that means something. OSError: no picture can be made of it
    picture: Callable[[Path, float], contextlib.AbstractContextManager] | None = None
    # what a workflow makes from what is said in letters ("i2v": image to video, converting.kind_of): this kind's letter,
    # and the nodes that read one into a workflow. "": never part of that name
    letter: str = ""
    ins: frozenset = frozenset()
    # the node a workflow reads one with, and that node's input which names the file: a template that says it applies to
    # this kind is given the file there (the Enhance menu of such a file lists it). "": no template works on one
    load: str = ""
    load_input: str = "file"
    slow: bool = False           # an engine writes it over some time (a video): a file just changed is left to be finished
    owner: str = ""              # the extension that added it ("": the core)
    more: dict = field(default_factory=dict, compare=False)  # anything else its owner keeps with it


_kinds: dict[str, Kind] = {}
_by_ext: dict[str, Kind] = {}
_told: list[Callable[[], None]] = []


def on_change(tell: Callable[[], None]) -> None:
    """Called whenever the list changes (an extension's kinds added, or gone with it), and once now."""
    _told.append(tell)
    tell()


def _changed() -> None:
    for tell in list(_told):
        tell()


def add(kind: Kind) -> None:
    """A kind in the list. Its endings are its own: one that another kind has is an error, said at once."""
    taken = [e for e in kind.ext if e in _by_ext and _by_ext[e].id != kind.id]
    if taken:
        raise ValueError(f"The kind {kind.id} takes files ending in {', '.join(taken)}, which are {_by_ext[taken[0]].label.lower()} already.")
    drop(kind.id)
    _kinds[kind.id] = kind
    for e in kind.ext:
        _by_ext[e.lower()] = kind
    _changed()


def drop(id: str) -> None:
    """A kind out of the list (its extension turned off). Its files stay where they are, and are the library's again
    when the kind is back."""
    gone = _kinds.pop(id, None)
    for e in (gone.ext if gone else ()):
        _by_ext.pop(e.lower(), None)
    if gone:
        _changed()


def drop_of(owner: str) -> None:
    for k in [k for k in _kinds.values() if k.owner == owner]:
        drop(k.id)


def all() -> list[Kind]:  # noqa: A001 - read as kinds.all()
    return list(_kinds.values())


def get(id: str) -> Kind | None:
    return _kinds.get(id)


def of(path: str | Path) -> Kind | None:
    """The kind a file is of, by its name. None: not a file the library holds."""
    return _by_ext.get(Path(str(path)).suffix.lower())


def id_of(path: str | Path) -> str:
    """A file's kind (images.kind). A file of no kind in the list (its extension is off) is filed as a picture is:
    it is never asked for, since such files are not scanned."""
    k = of(path)
    return k.id if k else DEFAULT


def endings() -> tuple[str, ...]:
    """Every ending the library holds, to tell its files from the rest of a folder."""
    return tuple(_by_ext)


def made_by(node_types) -> str:
    """What a workflow or a job makes, by the nodes that save its result: the kind whose node is there. One that saves
    several kinds is the one that is not a picture (a video's workflow often saves a frame too)."""
    types = set(node_types)
    found = [k for k in _kinds.values() if k.out & types]
    return next((k.id for k in found if k.id != DEFAULT), DEFAULT)


def made_letter(node_types) -> str:
    """The letter of what a workflow makes (made_by)."""
    k = _kinds.get(made_by(node_types))
    return k.letter if k and k.letter else "i"


def read_letter(node_types) -> str:
    """The letter of what a workflow starts from, by the nodes that read a file into it: a kind that is not a picture
    first (a video's workflow often reads a picture too), then a picture, else "t" (words alone)."""
    types = set(node_types)
    found = [k for k in _kinds.values() if k.letter and k.ins & types]
    return next((k.letter for k in found if k.id != DEFAULT), found[0].letter if found else "t")


def by_letter(letter: str) -> Kind | None:
    return next((k for k in _kinds.values() if k.letter == letter), None)


@contextlib.contextmanager
def picture(path: str | Path, at: float) -> Iterator:
    k = of(path)
    if k is None or k.picture is None:
        raise OSError(f"{Path(str(path)).name} has no picture to show.")
    with k.picture(Path(str(path)), at) as im:
        yield im
