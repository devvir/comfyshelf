"""HADM (Human Artifact Detection Models, Boston University and Adobe Research): a detector that draws a box around
each malformed hand, face, arm, leg, foot or torso, and around missing or extra body parts. Its boxes could drive
fixes, such as Enhance redrawing only the box.

Listed, not offered: its code has no licence, so ComfyShelf may not install it for anyone. It also needs an old
research stack (detectron2, apex, deepspeed 0.6.5) made for NVIDIA GPUs.
"""
from __future__ import annotations

from .. import Checker, Needs

CHECKER = Checker(
    "hadm", "HADM", "boxes around malformed body parts", "detector", 10,
    needs=Needs(gpu_gb=8, cpu="slow"),
    lost="Without it, flaws are named but not located, so they cannot be fixed automatically.",
    unavailable="Its code has no licence, so ComfyShelf cannot install it.")
