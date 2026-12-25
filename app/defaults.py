"""The model you use by default for a family and what it makes: "use this one when something needs a Wan 2.2 image to
video model". Set in Library > Models (Use by default). A template, a Convert to video entry, Extend or New task that
needs a model of that family and kind starts on yours instead of the file the template names; the template is left
as it is, and its list still offers every model.

What a model makes is makes.of (what you said, else what its templates and name say): a model is the default for
each kind it makes, and a slot is filled by the default for the first kind its own file makes that has one. For a
Wan 2.2 pair the high-noise file is chosen; its low-noise file comes with it (families.low_partner).

The order, where a template's model is chosen (follow.choose, generate.choose): the model the file it is applied
to was made with (extending a video: the same model), then your default, then the template's own file."""
from __future__ import annotations

from . import db, families

SET = "default:"  # settings key prefix: "default:<family>:<kind>" -> the model file


def chosen(c) -> dict[tuple[str, str], str]:
    """Every default: {(family, kind): file}."""
    out = {}
    for r in c.execute("SELECT key, value FROM settings WHERE key LIKE ?", (SET + "%",)):
        fam, _, kind = r["key"][len(SET):].partition(":")
        if fam and kind:
            out[(fam, kind)] = r["value"]
    return out


def kinds_of(c, file: str) -> list[str]:
    """The kinds this file is the default for."""
    return [k for (_f, k), v in chosen(c).items() if v == file]


def choose(c, file: str, family: str, kinds: list[str], on: bool) -> None:
    """This file the default for each of these kinds of its family (on), or no longer the default for any (off)."""
    if on:
        for k in kinds:
            db.set_setting(c, f"{SET}{family}:{k}", file)
    else:
        c.execute("DELETE FROM settings WHERE key LIKE ? AND value = ?", (SET + "%", file))
        c.commit()


def for_slot(c, file: str, have: list[str], picks: dict[tuple[str, str], str] | None = None) -> str | None:
    """The default to use in place of a template's own model file: of its family, for the first kind it makes that has
    one, and among the engine's files (have). None: no default, or it is that file already."""
    from . import makes
    picks = chosen(c) if picks is None else picks
    if not picks:
        return None
    from . import shelf
    fam = shelf.family_of(c, file)  # what the user set counts (Library > Models)
    if not fam:
        return None
    kinds, _how = makes.of(file, fam, makes.overrides(c))
    for k in kinds:
        pick = picks.get((fam, k))
        if pick and pick != file and families.present(pick, have) and families.noise_role(pick) == families.noise_role(file):
            return pick
    return None
