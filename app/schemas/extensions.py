"""Extensions (app/extensions): what is there, for the page to run and for Settings > Extensions."""
from __future__ import annotations

from ._base import Out


class ExtensionNeed(Out):
    name: str                # as the page asks for it: movies:writing
    label: str               # what it is for
    optional: bool = False   # it works without


class Extension(Out):
    id: str
    label: str
    version: str
    description: str
    shipped: bool            # comes with ComfyShelf: it can be switched off, not removed
    enabled: bool
    error: str | None = None  # why it does not run, though it is on
    containers: str | None = None        # how those it brings are: running, starting or failed; none: it brings none
    containers_error: str | None = None  # why they do not run
    page: str | None = None   # its page code's address, with a mark of its version
    needs: list[ExtensionNeed] = []  # what it needs to work, by name (app/needs)
    requires: list[str] = []  # the extensions it cannot work without, by id
    uses: list[str] = []      # those it does more with
    docs: list[str]           # its pages of the documentation and their pictures (docs/): their addresses
