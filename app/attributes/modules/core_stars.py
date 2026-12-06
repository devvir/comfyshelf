"""Stars: yours, else the ones predicted from the automatic aesthetic score."""
from .. import Attribute, Module, Show

MODULE = Module("core_stars", "Stars", builtin=True, attributes=(
    Attribute("stars", "Stars", "rating", "user", options={"min": 1, "max": 5, "predicted": True}, show=Show(sidebar=30, panel=True, card=True)),
))
