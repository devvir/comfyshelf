"""What Inspect found (app/inspection): whether an image was checked and came out clean or flagged, and its flaws.
Kept like values people give, per space, so a wrong flag can be corrected by hand. What each checker said is in the
image's details (inspections), not here: it is read one image at a time, never listed."""
from __future__ import annotations

from .. import Module, Show
from ..kit import attribute
from ...inspection.flaws import FLAWS

IMAGES = ("images",)  # Inspect checks pictures only

MODULE = Module("core_inspection", "Inspection", builtin=True, attributes=(
    attribute("checked", "Checked", "choice", options={"choices": {"clean": "clean", "flagged": "flagged"}, "none": "not checked"},
              show=Show(sidebar=35, panel=True, axis=True), kinds=IMAGES),
    attribute("flaws", "Flaws", "choice", many=True, options={"choices": dict(FLAWS), "none": "none noted", "any": "any flaw"}, show=Show(sidebar=36, panel=True, axis=True), kinds=IMAGES),
))
