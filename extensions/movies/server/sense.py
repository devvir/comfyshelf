"""What goes without saying to a person, and has to be said to a video model: that people walk forwards, and that a kiss on
the cheek is a greeting.

heard() says what is not to be heard: a model told that somebody speaks, and not what, makes the words up.
RULES is said in every scene. It is a text of the movie's, which its maker can change (its settings). A model that makes a
scene in a few steps reads no negative prompt, so what should not happen cannot be listed: what should is said instead.
GESTURES are said only in a shot that has one: named where there is none, a model would make it."""
from __future__ import annotations

import re

RULES = "People face the way they move. The place, its light and who is in the background stay the same from one shot to the next."

# (what finds it, what it is, and what in the shot already says so)
GESTURES = (
    (re.compile(r"\b(?:walk(?:s|ed|ing)?|stroll(?:s|ed|ing)?|march(?:es|ed|ing)?|camin\w+)\b", re.I),
     "They walk forwards, face and body turned the way they go.",
     re.compile(r"\b(?:forwards?|backwards?|(?:his|her|their) (?:face|back)|hacia atrás|de espaldas|de frente)\b", re.I)),
    (re.compile(r"\b(?:opposite|other|contrary) (?:directions?|ways?|sides?|ends?)\b|\b(?:towards?|to) each other\b|\bmeet(?:s|ing)? (?:in the middle|halfway)\b|\bdirección (?:contraria|opuesta)\b", re.I),
     "They come from the two ends of the place, facing each other, and stop when they meet in the middle.",
     re.compile(r"\b(?:two ends|far end|facing each other|face to face)\b", re.I)),
    (re.compile(r"\b(?:kiss(?:es|ed|ing)?|peck(?:s|ed|ing)?)\b[^.!?\"]{0,40}\bcheeks?\b|\bcheeks?\b[^.!?\"]{0,20}\bkiss(?:es)?\b|\bbes\w*\b[^.!?\"]{0,40}\bmejillas?\b", re.I),
     "It is an everyday greeting between friends: one light, quick touch of cheek to cheek, lips closed, and both step back at once, smiling.",
     re.compile(r"\b(?:everyday greeting|cheek to cheek)\b", re.I)),
)


def rules(movie: dict) -> str:
    """What is said in every scene: the movie's own words, or these when it has none."""
    own = (movie.get("brief") or {}).get("rules")
    return own.strip() if own is not None else RULES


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


def heard(shots: list[dict]) -> str:
    """What is heard of voices besides the lines."""
    said, murmur = any(lines(s["text"]) for s in shots), any(wordless(s["text"]) for s in shots)
    if murmur:
        return "Apart from the lines written here, talk is a low murmur with no words to make out." if said else "The talk is a low murmur, with no words to make out."
    return "Nobody says anything else." if said else "Nobody speaks."


def gestures(text: str) -> str:
    """What the gestures in a shot are, when it does not say so itself."""
    plain = re.sub(_QUOTED, " ", text)
    return " ".join(says for find, says, told in GESTURES if find.search(plain) and not told.search(plain))
