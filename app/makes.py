"""What a model makes: text to image, image to image, text to video, image to video, video to video (converting.KINDS).

A family makes what its workflows make: its recipes (text to image) and the templates whose own model is of that
family, each told by its nodes (converting.kind_of). A model makes what the templates made for it make (the same file
in any precision, either of a high- and low-noise pair) and what its name says by the usual words (i2v, t2v, ti2v,
fl2va...), of what its family makes; with neither, everything its family makes. You can say otherwise in Tools > Models, where a family makes more than one kind;
what you say is kept as a family you set is ("makes:" settings). New task offers the models that make its kind.

Nothing here names a model: the families' kinds come from the workflows there are, and the words from how files
are named."""
from __future__ import annotations

import json
import re
import time

from . import converting, db, families, templates

ORDER = list(converting.KINDS)  # t2i, i2i, t2v, i2v, v2v
SET = "makes:"  # settings key prefix: a model file -> the kinds you said it makes, comma-separated
# how a file's name says what it makes (whole words of it: "i2v" in wan2.2_i2v_..., not in "hi2vx")
WORDS = [(r"ti2v", {"t2v", "i2v"}), (r"i2v|fl2va|flf2v|fl2v|first[-_ ]?last", {"i2v"}), (r"t2v", {"t2v"}),
         (r"v2v|animate", {"v2v"}), (r"edit|kontext|inpaint", {"i2i"}), (r"t2i", {"t2i"})]
_EDGE = r"(?<![a-z0-9]){}(?![a-z])"

_seen: tuple[float, dict, list] = (0.0, {}, [])  # (when, family -> kinds, [(form_key, kinds)] of the templates' own models)
TTL = 60.0


def _read() -> tuple[dict[str, set[str]], list[tuple[str, set[str]]]]:
    """What each family's workflows make, and what each template's own model makes (read once a minute)."""
    global _seen
    if time.time() - _seen[0] < TTL:
        return _seen[1], _seen[2]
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
            fam = families.of_file(model) or (families.other_match(model) if model else None)
            if not model or not fam:
                continue
            kind = converting.kind_of(wf)
            fams.setdefault(fam, set()).add(kind)
            own.append((_key(model), {kind}))
    _seen = (time.time(), fams, own)
    return fams, own


def _key(file: str) -> str:
    """A model's name to compare: without precision (families.form_key), and one key for both of a high- and
    low-noise pair (Wan 2.2's two models make the same)."""
    return re.sub(r"(high|low)noise", "", families.form_key(file))


def of_family(family: str | None) -> list[str]:
    """What a family's models can make, in the usual order (empty: a family nothing is known to run)."""
    return [k for k in ORDER if k in _read()[0].get(family or "", set())]


def guess(file: str, family: str | None) -> tuple[list[str], str]:
    """What a model makes, as ComfyShelf tells it: (kinds, how: template / name / family)."""
    fams, own = _read()
    can = fams.get(family or "", set())
    key = _key(file)
    made = set().union(*[k for f, k in own if f == key]) if key else set()
    name = file.replace("\\", "/").rsplit("/", 1)[-1].lower()
    said = set().union(*[k for rx, k in WORDS if re.search(_EDGE.format(rx), name)])
    said = said & can if can else said
    if made or said:
        return [k for k in ORDER if k in made | said], "template" if made else "name"
    return [k for k in ORDER if k in can], "family"


def overrides(c) -> dict[str, list[str]]:
    return {r["key"][len(SET):]: [k for k in r["value"].split(",") if k in converting.KINDS]
            for r in c.execute("SELECT key, value FROM settings WHERE key LIKE ?", (SET + "%",))}


def of(file: str, family: str | None, over: dict[str, list[str]]) -> tuple[list[str], str]:
    """What a model makes: what you said (how: set), else the guess."""
    if file in over:
        return over[file], "set"
    return guess(file, family)


def put(c, file: str, kinds: list[str] | None) -> None:
    """What a model makes, said (None or empty: ComfyShelf tells again)."""
    if kinds:
        db.set_setting(c, SET + file, ",".join(k for k in ORDER if k in kinds))
    else:
        c.execute("DELETE FROM settings WHERE key = ?", (SET + file,))
        c.commit()
