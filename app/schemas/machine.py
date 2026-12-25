"""The machine's load (routes/machine.py)."""
from __future__ import annotations

from ._base import Out


class MachineLoad(Out):
    on: bool                        # the setting: shown in the top bar
    cpu: float | None = None        # the processors' time spent working, 0-100; None: not known (yet)
    ram_used: int | None = None     # bytes; None: this machine does not say
    ram_total: int | None = None
    swap_used: int | None = None
    swap_total: int | None = None


class Disk(Out):
    holds: list[str]                # what ComfyShelf keeps on it ("Output", "ComfyShelf data", "Models"...)
    total: int                      # bytes
    free: int                       # bytes free for ComfyShelf (what its user may still write)


class OutputFolder(Out):
    folder: str                     # as the machine names it; "" inside ComfyShelf's data
    reachable: bool                 # files can be filed into it now (its drive is there)
    waiting: int                    # new files in the staging folder, waiting for it
    setting: str | None = None      # the folder Settings names, while it is being applied ("" back inside)
    error: str | None = None        # why it could not be applied
