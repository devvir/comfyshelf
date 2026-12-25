"""What a model makes: text to image, image to image, text to video, image to video, video to video (converting.KINDS).

A family makes what its workflows make: its recipes (text to image) and the templates whose own model is of that
family, each told by its nodes (converting.kind_of). A model makes what the templates made for it make (the same file
in any precision, either of a high- and low-noise pair) and what its name says by the usual words (i2v, t2v, ti2v,
fl2va...), of what its family makes; with neither, everything its family makes.

Nothing here names a model: the families' kinds come from the workflows there are, and the words from how files
are named."""
from __future__ import annotations

import json
import re
import time

from .. import converting, db, families, templates
from . import Book  # (this module is loaded when the first book is opened)
from ._base import Source, only_one

# how a file's name says what it makes. The video words stand out wherever they are (smoothMixWan2214B_t2vV40High,
# wan22RemixT2VI2V); the others count as whole words only
WORDS = [(r"ti2v", {"t2v", "i2v"}), (r"(?<!t)i2v", {"i2v"}), (r"t2v", {"t2v"}),
         *((rf"(?<![a-z0-9])(?:{w})(?![a-z])", k) for w, k in ((r"fl2va|flf2v|fl2v|first[-_ ]?last", {"i2v"}), (r"v2v|animate", {"v2v"}),
                                                               (r"edit|kontext|inpaint", {"i2i"}), (r"t2i", {"t2i"})))]
KEEP = 60.0  # seconds
_kept: tuple[float, object, dict, list] = (0.0, None, {}, [])  # when, from which database, family -> kinds, [(key, kinds)] of the templates' own models


def own_kind(wf: dict, book: Book) -> str:
    """What a workflow's own model makes in it. With the models of two families (Z-Image draws a picture, Wan makes it
    a video), the first makes the picture the other goes on from, not what comes out at the end."""
    kind = converting.kind_of(wf)
    made = {book.family(m)[0] for m in converting.own_models(wf)} - {""}
    return {"t2v": "t2i", "i2v": "i2i", "v2v": "i2i"}.get(kind, kind) if len(made) > 1 else kind


def _read(c) -> tuple[dict[str, set[str]], list[tuple[str, set[str]]]]:
    """What each family's workflows make, and what each template's own model makes."""
    global _kept
    where = c and db._path
    if time.time() - _kept[0] < KEEP and _kept[1] == where:
        return _kept[2], _kept[3]
    book = Book(c)
    fams: dict[str, set[str]] = {f: {"t2i"} for f in families.FAMILIES if families.recipes(f)}
    own: list[tuple[str, set[str]]] = []
    for g in templates.index():
        for t in g["templates"]:
            f = templates.file(t["path"])
            try:
                wf = json.loads(f.read_text()) if f else None
            except (OSError, ValueError):
                continue
            if not isinstance(wf, dict):
                continue
            model = converting.own_model(wf)
            fam = book.family(model)[0] if model else ""
            if not fam:
                continue
            kind = own_kind(wf, book)
            fams.setdefault(fam, set()).add(kind)
            own.append((_key(model), {kind}))
    _kept = (time.time(), where, fams, own)
    return fams, own


def _key(file: str) -> str:
    """A model's name to compare: without precision (families.form_key), and one key for both of a high- and
    low-noise pair (Wan 2.2's two models make the same)."""
    return re.sub(r"(high|low)noise", "", families.form_key(file))


def _made(c, file: str) -> set[str]:
    """What the templates made for a file make."""
    key = _key(file)
    return set().union(*[k for f, k in _read(c)[1] if f == key]) if key else set()


def _words(file: str, words=WORDS) -> set[str]:
    """What a file's name says it makes."""
    name = file.replace("\\", "/").rsplit("/", 1)[-1].lower()
    return set().union(*[k for rx, k in words if re.search(rx, name)])


def starts_of(text: str, how: str) -> tuple[str | None, str] | None:
    """What a video model starts from by the usual words in its name (Source.starts)."""
    said = _words(text, WORDS[:3])  # (a first and last frame model can often do without the pictures: no limit)
    return (only_one(said), how) if said else None


def of_family(c, family: str | None) -> list[str]:
    """What a family's models can make, in the usual order (empty: a family nothing is known to run)."""
    can = _read(c)[0].get(family or "", set())
    return [k for k in converting.KINDS if k in can]


class Workflows(Source):
    rank = 50

    def kinds(self, file, family):
        can, made, said = _read(self.c)[0].get(family, set()), _made(self.c, file), _words(file)
        said = said & can if can else said
        if made or said:
            return [k for k in converting.KINDS if k in made | said], "template" if made else "name"
        return None

    def starts(self, file):
        return starts_of(file, "name")


SOURCE = Workflows
