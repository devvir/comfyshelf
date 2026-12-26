"""What the prompt helper tells the language model (app/prompting): a style for each family of models, and its other tasks."""
from __future__ import annotations

from . import Entry, Field, Texts


def _styles() -> list[Entry]:
    from .. import prompting
    return [Entry(s.id, s.label, {"instructions": s.instructions, "families": ", ".join(s.families), "about": s.for_}) for s in prompting.shipped().values()]


def _clean() -> str:
    from .. import adult, prompting
    return "" if adult.allowed() else prompting.CLEAN


WHY = "Added while adult content is off in Settings > ComfyUI > Explore."


def _tasks() -> list[Entry]:
    from .. import prompting as p
    return [
        Entry("describe", "Describe a picture", {"text": p.DESCRIBE_SYSTEM}, tip="Used by Describe the picture.", holes={"what": "images or videos, as the model chosen makes"}),
        Entry("parts", "Split a story", {"text": p.SPLIT}, tip="Used for a long video made in parts, such as with Wan.", holes={"n": "how many parts"}),
        Entry("learned", "Your corrections", {"text": p.LEARNED}, tip="Said before the prompts you corrected, which are added to a style's instructions.", holes={"examples": "the prompts you corrected that are closest to this one"}),
    ]


TEXTS = [
    Texts("prompting.styles", "Prompt styles", "Prompt helper", (
        Field("instructions", "Instructions", "What the language model is told before your words."),
        Field("families", "Model families", "The families of models it is for, separated by commas, such as sdxl, sd15. An asterisk stands for every family no other style names.", lines=False),
        Field("about", "Made for", "Said beside the style's name.", lines=False)),
        _styles, why=WHY, tip="How your words are turned into a prompt, for each kind of model.", order=10, fixed=False, grows="prompt style", always=_clean),
    Texts("prompting.tasks", "Other tasks", "Prompt helper", (Field("text", "Instructions", "What the language model is told."),), _tasks, order=20, always=_clean, why=WHY),
]
