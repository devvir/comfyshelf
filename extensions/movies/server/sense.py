"""What goes without saying to a person, and has to be said to a video model: that people walk forwards, and that a kiss on
the cheek is a greeting.

heard() says what is not to be heard: a model told that somebody speaks, and not what, makes the words up.
rules() is said in every scene. A model that makes a scene in a few steps reads no negative prompt, so what should not happen
cannot be listed: what should is said instead. gestures() are said only in a shot that has one: named where there is none, a
model would make it. The words themselves are texts their user can change (words.py)."""
from __future__ import annotations

import re

from . import words

def rules(movie: dict) -> str:
    """What is said in every scene: the movie's own words, or the space's when it has none."""
    own = (movie.get("brief") or {}).get("rules")
    return own.strip() if own is not None else words.say(movie, words.SAID, "always")


_QUOTED = r'"[^"]*"|“[^”]*”|«[^»]*»'
_WRITTEN = re.compile(r"\b(sign|label|caption|screen|title|letter|note|headline|banner|poster|written|reads|reading|text)\b[^.\"“«]*$", re.I)
_TALK = re.compile(r"""\b(?:talk(?:s|ing)?|speak(?:s|ing)?|chat(?:s|ting)?|discuss(?:es|ing)?|argu(?:es?|ing)|convers(?:es?|ing)|gossip(?:s|ing)?|(?:says?|tells?|asks?|answers?|repl(?:y|ies)|explains?|
    whispers?|shouts?|yells?)|habla[n]?|hablando|charla[n]?|conversa[n]?|discute[n]?|dice[n]?|cuenta[n]?|pregunta[n]?|responde[n]?|explica[n]?)\b""", re.I | re.X)


def lines(text: str) -> list[int]:
    """Which quotes in a text (from 0) are said, and not words on a sign."""
    pieces = re.split(f"({_QUOTED})", text)
    return [k // 2 for k in range(1, len(pieces), 2) if not _WRITTEN.search(pieces[k - 1])]


def wordless(text: str) -> bool:
    """Whether somebody talks in a shot that does not say what."""
    return not lines(text) and bool(_TALK.search(re.sub(_QUOTED, " ", text)))


def heard(movie: dict, shots: list[dict]) -> str:
    """What is heard of voices besides the lines."""
    said, murmur = any(lines(s["text"]) for s in shots), any(wordless(s["text"]) for s in shots)
    return words.say(movie, words.SAID, f"voices.{'both' if said and murmur else 'murmur' if murmur else 'lines' if said else 'none'}")


def gestures(movie: dict, text: str) -> str:
    """What the gestures in a shot are, when it does not say so itself."""
    plain, out = re.sub(_QUOTED, " ", text), []
    for e in words.of(words.GESTURES, movie).values():
        find, unless = e.values["find"], e.values["unless"]
        if find and words.pattern(find).search(plain) and not (unless and words.pattern(unless).search(plain)):
            out.append(e.values["says"].strip())
    return " ".join(x for x in out if x)
