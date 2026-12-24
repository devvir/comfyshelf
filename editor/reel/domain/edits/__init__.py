"""Edits: every change a person can make to a project.

An edit is a small immutable value naming what to change ("split clip c3 at frame 120"). `apply` returns the changed
project, checked whole, or raises an EditError and changes nothing. Edits are what the history records and what the
API receives, so each has a `name` that is stable across versions.

Adding an edit is one new file in this package defining a subclass of `Edit` with a `name`; it is found by file name.
"""
from dataclasses import dataclass
from importlib import import_module
from pkgutil import iter_modules
from typing import ClassVar, Protocol

from ..model import Project


class Ids(Protocol):
    """Where new ids come from. The host decides their form; the domain only needs them unique within a project."""

    def new(self, prefix: str) -> str: ...


@dataclass(frozen=True)
class Edit:
    name: ClassVar[str]    # how the API and the history call it
    label: ClassVar[str]   # what the person sees ("Undo Split")

    def apply(self, project: Project, ids: Ids) -> Project:
        return self.change(project, ids).checked()

    def change(self, project: Project, ids: Ids) -> Project:  # the edit itself; `apply` checks the result
        raise NotImplementedError


def _found() -> dict[str, type[Edit]]:
    found: dict[str, type[Edit]] = {}
    for m in iter_modules(__path__):
        mod = import_module(f"{__name__}.{m.name}")
        for v in vars(mod).values():
            if isinstance(v, type) and issubclass(v, Edit) and v is not Edit and v.__module__ == mod.__name__:
                found[v.name] = v
    return found


EDITS: dict[str, type[Edit]] = _found()
