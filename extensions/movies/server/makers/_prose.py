"""A scene as one paragraph in the present tense, as most video models read best: each cut named in a sentence of its
own, the framing said again after it, and whoever is there described again, since a name says nothing to a model."""
from __future__ import annotations

import re

from .. import camera, script, sense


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
    lines = [script._sentence(r.named(x)) for x in (*r.every_scene(), r.scene.get("place") or "", r.scene.get("around") or "") if x.strip()]
    again, heard = r.where(), set()
    for k, s in enumerate(r.shots):
        stands, frame = _again(r), script.framed(s)
        begins = s.get("into") or "cut"
        if k and cuts:
            how = "A hard cut transitions to" if begins == "cut" else camera.said("into", begins)
            lines.append(script._sentence(f"{how} {frame or 'a new shot'}{' in the same place' if again else ''}"))
            if again:
                lines.append(r.named(r.where(), stands))
            lines += [x for x in (r.remain(k, stands),) if x]
        elif frame:
            lines.append(script._sentence(frame))
        text = r.voiced(r.happens(s), heard) if speaks else unspoken(r.happens(s))
        lines += [script._sentence(x) for x in (r.named(text, stands), camera.said("move", s.get("move") or "")) if x.strip()]
        if speaks and (s.get("sound") or "").strip():
            lines.append(script._sentence(f"Sound: {r.named(s['sound'].strip(), stands)}"))
    if speaks:
        lines.append(sense.heard(r.shots))
    return " ".join(lines)


_SAYS = r"(?:says|asks|replies|answers|whispers|shouts|yells|adds|cries|murmurs|screams|sings)"
_QUOTE = r"(?:\"[^\"]*\"|“[^”]*”|«[^»]*»)"
_WRITTEN = r"\b(?:sign|label|caption|screen|title|letter|note|headline|banner|poster|written|reads|text)\b"


def unspoken(text: str) -> str:
    """A shot without what is said in it, for a model that makes no sound: "Paula says: "Go."" is Paula talking. What is
    written on a sign stays."""
    text = re.sub(rf"{_QUOTE}\s*,?\s*{_SAYS}\s+([^.,;:!?\"“«]+)", r"\1 talks", text)
    text = re.sub(rf"\b{_SAYS}\b[^\"“«.]{{0,40}}[:,]?\s*{_QUOTE}\.?", "talks.", text)
    pieces = re.split(rf"({_QUOTE})", text)
    pieces[1::2] = [q if re.search(_WRITTEN + r"[^.\"“«]*$", pieces[2 * k], re.I) else "" for k, q in enumerate(pieces[1::2])]
    return re.sub(r"\s+([.,!?])", r"\1", re.sub(r"\s{2,}", " ", "".join(pieces))).strip(" ,")
