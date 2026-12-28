"""The machine's engines, one for each card (routes/engines.py)."""
from __future__ import annotations

from ._base import Out


class CardEngine(Out):
    id: str                  # gpu0, gpu1...
    label: str               # the card's name
    state: str               # running | idle | waiting (for the machine's memory) | aside | silent | stuck (it stopped working on a job, and is being restarted) | stopped (by root)
    job: str | None = None   # the job it runs
    why: str | None = None   # set aside: what it failed on
    again: float | None = None  # set aside: when it is tried again
    again_in: int | None = None  # set aside: in how many seconds
    models: list[str] = []   # the model files it has loaded
    free: int | None = None    # bytes free on the card (None: the engine does not say)
    total: int | None = None   # the card's memory in bytes


class Speed(Out):
    on: bool                # root turned it on (Settings, ComfyUI, Several cards)
    ready: bool             # a job alone in the queue can be given every card now
    why: str | None = None  # on and not ready: why, in a sentence
