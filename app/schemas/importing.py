"""Importing another ComfyShelf (routes/importing.py, app/importing)."""
from __future__ import annotations

from pydantic import BaseModel, Field

from ._base import Out
from .export import ExportSpace, ExportUser


class ShelfImportKind(Out):
    n: int  # how many the other install has
    fetch: int | None = None  # files: how many this install lacks
    bytes: int | None = None  # their size
    new: int | None = None  # users: how many are not here


class ShelfImportQuestion(Out):
    id: str  # users | details | attributes | models | workflows | templates | uploads | packs
    about: str  # the kind it belongs to: shown with it, and only while it is ticked
    items: list[str] = []  # what it is about (names, files), when they can be listed
    n: int | None = None  # how many, when they cannot
    answers: list[str]  # the first is the suggested one
    answer: str


class ShelfImportProgress(Out):
    files: int
    bytes: int
    done_files: int
    done_bytes: int
    file: str | None = None  # the one coming over now
    changed: int = 0  # files that changed on the other install after the check: left out (Check again brings them)


class ShelfImportState(Out):
    stage: str  # checking | ready | fetching | applying | done | failed
    address: str | None = None
    error: str | None = None
    failed: str | None = None  # the stage that failed
    started: float | None = None
    kinds: dict[str, ShelfImportKind] = {}
    choices: dict[str, bool] = {}
    questions: list[ShelfImportQuestion] = []
    users: list[ExportUser] = []
    spaces: list[ExportSpace] = []
    progress: ShelfImportProgress | None = None  # the fetch's
    step: str | None = None  # applying: the kind being merged now
    applied: dict[str, int] | None = None  # done: how many of each kind were added
    into: int | None = None  # without users: the space every image goes into
    room: list[str] = []  # where the disk has too little room for what is ticked: a sentence each


class ShelfImportCheck(BaseModel):
    address: str = Field(min_length=1, max_length=300)
    password: str = Field(max_length=300)


class ShelfImportChoose(BaseModel):
    choices: dict[str, bool] = {}
    answers: dict[str, str] = {}
    into: int | None = None  # without users: the space every image goes into (root's own when not said)
