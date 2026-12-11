"""The flaws every checker answers in: an image's Flaws attribute lists these. A checker maps what its model says
onto them (MagicAssessor's labels, a vision model's words, extra hands counted)."""
from __future__ import annotations

FLAWS: dict[str, str] = {   # id: as the gallery shows it
    "hands": "hands",
    "feet": "feet",
    "face": "face",
    "limbs": "arms or legs",
    "body": "body",
    "posture": "posture",
    "anatomy": "anatomy",
    "animals": "animals",
    "objects": "objects",
    "materials": "materials",
    "details": "details",
    "proportions": "proportions",
    "colours": "colours",
    "lighting": "light and shadow",
    "overlaps": "overlapping things",
    "placement": "placement",
    "other": "other",
}

# What each flaw covers, for a vision model asked in words (vision.py), and for the docs.
MEANS: dict[str, str] = {
    "hands": "wrong number of fingers, fused or twisted fingers, impossible joints",
    "feet": "wrong number of toes, twisted or malformed feet",
    "face": "asymmetric, melted or duplicated features, extra faces",
    "limbs": "extra, missing or malformed arms or legs",
    "body": "twisted spine, impossible torso",
    "posture": "a pose the body or gravity would not allow",
    "anatomy": "several human anatomy flaws at once",
    "animals": "animal limbs, heads or poses that are wrong",
    "objects": "objects with wrong shapes or parts joined in impossible ways",
    "materials": "a material that looks like another (metal with wood grain)",
    "details": "broken or nonsensical details, often in the background",
    "proportions": "sizes that do not fit together (a mosquito larger than a hand)",
    "colours": "colours that do not occur together in the real world",
    "lighting": "shadows or highlights that do not match the light",
    "overlaps": "things passing through each other",
    "placement": "things floating, or reflections that do not match",
    "other": "anything else that cannot be",
}


def known(ids) -> tuple[str, ...]:
    """The flaw ids among these, each once, in FLAWS' order."""
    have = set(ids)
    return tuple(f for f in FLAWS if f in have)
