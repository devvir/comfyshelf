"""The texts ComfyShelf tells a model (routes/texts.py)."""
from __future__ import annotations

from pydantic import BaseModel, Field

from ._base import Out


class TextField(Out):
    id: str
    label: str
    tip: str
    lines: bool                    # more than one line of text


class TextHole(Out):
    name: str                      # in braces in the text
    is_: str = Field(alias="is")   # what is put there


class TextEntry(Out):
    id: str
    label: str
    group: str
    tip: str
    holes: list[TextHole]
    off: bool
    own: bool                      # added by the user
    changed: bool                  # one of ComfyShelf's, said otherwise here
    values: dict[str, str]         # by field
    first: dict[str, str] | None   # ComfyShelf's own; none: the user's


class TextSet(Out):
    id: str
    label: str
    group: str
    tip: str
    grows: str                     # what an entry of the user's own is called; "": none can be added
    switches: bool                 # its entries can be switched off
    always: str                    # what is added whatever the texts say
    why: str                       # why, and what changes it
    fields: list[TextField]
    entries: list[TextEntry]


class TextAdded(Out):
    id: str


class TextBody(BaseModel):
    values: dict[str, str] = {}
    label: str | None = Field(None, max_length=200)
    group: str | None = Field(None, max_length=200)
    off: bool | None = None
