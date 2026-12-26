"""A scene as one paragraph in the present tense, as most video models read best: each cut named in a sentence of its
own, the framing said again after it, and whoever is there described again, since a name says nothing to a model."""
from __future__ import annotations

from .. import script, words


def _again(r: script.Reading):
    """What a name stands for in a shot: all of how they look the first time, then in few words."""
    seen: set[int] = set()

    def stands(i: int) -> str:
        whole, what = r.stands_for(i), (r.cast[i].get("what") or "").strip()
        same = [j for j in r.there if j != i and (r.cast[j].get("what") or "").strip() == what]
        first = i not in seen
        seen.add(i)
        return whole if first or not what or same else f"the {what}"
    return stands


def paragraph(r: script.Reading, speaks: bool = True, cuts: bool = True) -> str:
    said = lambda id: words.say(r.movie, words.SAID, id)  # noqa: E731
    return script.spelled(r, "prose", lambda: _again(r), speaks, cuts, across=said("sound.cuts") if speaks and cuts and len(r.shots) > 1 else "",
                          music=said("music.on" if r.movie.get("music") else "music.off") if speaks else "")
