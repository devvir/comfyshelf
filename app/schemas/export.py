"""What another ComfyShelf reads when it imports this one (routes/export.py)."""
from __future__ import annotations

from ._base import Out


class ExportUser(Out):
    name: str
    role: str
    disabled: bool


class ExportSpace(Out):
    slug: str
    name: str
    owner: str | None


class ExportKind(Out):
    n: int
    bytes: int


class ExportPack(Out):
    url: str
    commit: str


class ExportSummary(Out):
    version: int  # the database's (its migrations)
    import_version: int = 0  # the last migration that changed what an import reads: an install that lacks it refuses
    users: list[ExportUser]
    spaces: list[ExportSpace]
    kinds: dict[str, ExportKind]  # images, trash, artifacts, models, uploads, workflows, templates
    queued: int
    packs: list[ExportPack]  # the engine's node packs (its packs.txt)


class ExportFile(Out):
    path: str  # from its kind's folder
    size: int
    sha256: str | None = None  # None: a big file not hashed yet
    space: str | None = None  # images: the space's slug
    id: int | None = None  # artifacts: the row it belongs to
    job: str | None = None  # artifacts: the job whose image it belongs to


class ExportFiles(Out):
    kind: str
    files: list[ExportFile]
