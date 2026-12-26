"""Extensions (app/extensions): what is there, for the page to run and for Settings > Extensions."""
from __future__ import annotations

from ._base import Out


class Extension(Out):
    id: str
    label: str
    version: str
    description: str
    shipped: bool            # comes with ComfyShelf: it can be switched off, not removed
    enabled: bool
    error: str | None = None  # why it does not run, though it is on
    page: str | None = None   # its page code's address, with a mark of its version
    docs: list[str]           # its pages of the documentation and their pictures (docs/): their addresses
