"""The API's answers: the model archive (app/archive.py)."""
from __future__ import annotations

from ._base import Out


class ArchiveMove(Out):
    rel: str               # the model file under the models folder (diffusion_models/Wan/x.safetensors)
    action: str            # archive | restore | copy
    why: str               # you | limit | job | copy
    asked_at: float
    error: str | None      # why it was not done: listed until asked again or dismissed


class ArchiveProgress(Out):
    rel: str
    action: str
    done: int              # bytes
    total: int


class ArchiveSpace(Out):
    total: int             # bytes of models in the models folder
    limit: int             # the size limit (0: none)
    kept: int              # what the models marked Always keep take
    kept_over: bool        # the kept models alone are over the limit: it cannot be met


class ArchivedModel(Out):
    rel: str
    size: int
    archived_at: float
    on_disk: bool          # in the models folder too (a copy, or restored)
    complete: bool | None = None  # False: shorter than its own header says (a copy cut short); None: not told yet


class ArchiveSetting(Out):
    folder: str            # the folder set in Settings, not the archive's yet ("": the archive being turned off)
    error: str | None      # why it could not be set (tried again every minute)


class ArchiveState(Out):
    configured: bool       # an archive folder is set
    folder: str            # as the machine names it
    setting: ArchiveSetting | None  # the folder set in Settings, while it is being made the archive's
    reachable: bool
    moves: list[ArchiveMove]
    progress: ArchiveProgress | None
    space: ArchiveSpace
    archived: list[ArchivedModel]
    kept: list[str]        # file names marked Always keep
