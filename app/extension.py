"""What an extension may use of ComfyShelf's server. An extension imports this and nothing else of the app:

    from app.extension import APIRouter, database, library, may

Every name here is a promise (docs/dev/extensions.md lists them). One that changes or goes raises extensions.API, and
extensions made for the one before are switched off with a sentence saying so. Something missing is added here, on
purpose."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from . import events, may, media
from .attributes import Attribute, Hooks, Module, Show, Type
from .attributes.kit import attribute
from .attributes.types.text import by_name
from .db import connect as database

__all__ = ["APIRouter", "Attribute", "BaseModel", "HTTPException", "Hooks", "Module", "Show", "Type", "attribute", "by_name", "database", "events", "library",
           "may", "media"]


class library:  # noqa: N801 - used as a module is: library.file(id)
    """The files of the space the request is in."""

    @staticmethod
    def file(id: int):
        """A file's row (path, sha256, prompt_hash, width, height, job...). 404 when this space has no such file."""
        from . import users
        from .states import IMG
        r = database().execute(f"SELECT * FROM images WHERE id = ? AND profile = ? AND missing = {IMG.PRESENT}", (id, users.profile_id())).fetchone()
        if r is None:
            raise HTTPException(404, "That file is no longer in the gallery.")
        return r

    @staticmethod
    def beside(path, word: str):
        """A free name for a file made from this one, in its folder: "clip trimmed.mp4"."""
        from pathlib import Path

        from .replacing import beside
        return beside(Path(path), word)

    @staticmethod
    def join(parts, fit: str = "crop", name: str | None = None, metadata: dict[str, str] | None = None) -> int:
        """Videos one after another as a new one beside the first, which gives it what it was given (tags, stars...).
        parts: (id, start, end) each, in seconds, None for the video's own start or end. fit: how a video of another
        size than the first is made to fit, crop or bars. name: the file's. metadata: what it says it was made with, in
        place of the first's. The new file's id. ValueError, with a sentence, for what cannot be."""
        from . import users
        from .merging import merge
        return merge(database(), users.profile_id(), parts, fit, name, metadata)

    @staticmethod
    def take_place(id: int, new, label: str, keep: bool = False) -> int:
        """A new file in the place of one of the library's, which is kept as its artifact under this label, and in the
        gallery too when keep is set. The new file's id."""
        from . import context
        from .replacing import take_place
        return take_place(database(), context.settings, id, new, label, keep)
