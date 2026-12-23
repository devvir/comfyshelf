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


class ModelFolder(Out):
    slot: int              # 1: the built-in folder; 2 or 3
    label: str             # Built-in folder, Folder 2, Folder 3
    role: str              # main | archive | backup
    folder: str            # as the machine names it
    reachable: bool
    total: int             # bytes of models in it
    limit: int             # its max size (0: none; only mains have one)
    kept: int              # what the models marked Always keep take in it
    kept_over: bool        # the kept models alone are over its max size: it cannot be met
    # over its max size, and the models that may move do not bring it under (archive._limit_plan): what it still holds
    # after them, and how many models stay because they were used or added lately, are kept, or a queued job needs them
    stays_over: int | None = None
    held_recent: int = 0
    held_kept: int = 0
    held_queued: int = 0
    reading_use: bool = False  # which models were last used is still being read from the images: the limit waits for it


class ArchivedModel(Out):  # (a stored file)
    rel: str
    size: int
    archived_at: float
    on_disk: bool          # in a main too (a copy, or brought back)
    complete: bool | None = None  # False: shorter than its own header says (a copy cut short); None: not told yet


class ArchiveSetting(Out):
    slot: int              # the folder being set: 2 or 3
    folder: str            # as set in Settings ("": the folder being turned off)
    role: str              # main | archive | backup ("" when turned off)
    error: str | None      # why it could not be set (tried again every minute)


class Unreadable(Out):
    rel: str
    error: str             # why it could not be read


class Misplaced(Out):
    name: str              # a folder in the store that is not a kind's
    folder: str            # ... as the machine names it
    nested: bool           # a models folder copied whole into the store: it can be moved into place
    moving: bool           # being moved into place
    differ: list[str]      # its files that differ from the store's file of the same name (paths under both)
    count: int             # model files in it
    size: int              # bytes


class ArchiveState(Out):
    configured: bool       # a folder is an archive or a backup: the store
    role: str | None       # the store's: archive | backup
    folder: str            # the store's, as the machine names it
    setting: ArchiveSetting | None  # a folder set in Settings, while it is being set up
    reachable: bool        # the store's drive is there
    moves: list[ArchiveMove]
    progress: ArchiveProgress | None
    folders: list[ModelFolder]  # every folder, mains first
    misplaced: list[Misplaced]  # model files in the store where ComfyUI does not look: never listed as stored
    unreadable: list[Unreadable]  # stored files that could not be read (not checked until they change)
    archived: list[ArchivedModel]
    kept: list[str]        # file names marked Always keep
