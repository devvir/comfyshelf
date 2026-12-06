"""Portraits: who an image shows, by age and sex. Two choices, kept like any attribute people give. A new image's sex
is worked out from its prompt when the prompt says it (a woman, a man...); anything else is given by hand."""
import re

from app.attributes import Module, Show
from app.attributes.kit import attribute

SHOWN = Show(sidebar=150, menu=150, panel=True, create=True)
WORDS = {"female": re.compile(r"\b(woman|women|girl|female|lady)\b", re.I), "male": re.compile(r"\b(man|men|boy|male|gentleman)\b", re.I)}


def sex(attr, image):
    """From the prompt: the one sex it names (both, or neither: nothing)."""
    text = (image.get("positive") or "")
    found = [k for k, w in WORDS.items() if w.search(text)]
    return found[0] if len(found) == 1 else None


MODULE = Module("portrait", "Portraits", attributes=(
    attribute("age", "Age", "choice", options={"choices": {"child": "child", "young": "young", "adult": "adult", "old": "old"}}, show=SHOWN),
    attribute("sex", "Sex", "choice", options={"choices": {"female": "female", "male": "male"}}, show=SHOWN, compute=sex),
))
