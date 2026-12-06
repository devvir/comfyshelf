"""Palette: an image's main colour. A new type (colour: a #rrggbb value), with its own look on the page (page.js):
swatches in the sidebar, a colour picker to give one."""
import re

from fastapi import HTTPException

from app.attributes import Module, Show, Type
from app.attributes.kit import attribute
from app.attributes.types.text import by_name

HEX = re.compile(r"^#[0-9a-f]{6}$")


def clean(value):
    v = str(value or "").strip().lower()
    if not v:
        return []
    if not HEX.match(v):
        raise HTTPException(400, "Main colour: #rrggbb")
    return [v]


TYPES = [Type("colour", "Colour", "text", sort=by_name)]
MODULE = Module("palette", "Palette", attributes=(
    attribute("colour", "Main colour", "colour", clean=clean, show=Show(sidebar=160, menu=160, panel=True)),
))
