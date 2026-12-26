"""A project with its history: every step can be undone and redone.

A step is one or several edits applied together (a batch), recorded under one label, so "insert three clips and add a
transition" undoes in one go. A batch is all or nothing: if any edit in it fails, the document is unchanged.
"""
from dataclasses import dataclass, replace

from .edits import Edit, Ids
from .errors import EditError
from .model import Project

LIMIT = 500  # steps kept to undo


@dataclass(frozen=True)
class Step:
    label: str
    project: Project   # in `past`: the project before the step; in `future`: the project after it
    n: int = 0         # the step's serial number, kept through undo and redo (storage keeps a step once by it)


@dataclass(frozen=True)
class Document:
    project: Project
    past: tuple[Step, ...] = ()
    future: tuple[Step, ...] = ()   # what redo brings back, the next first
    revision: int = 0               # counts every change, undo and redo included, so a stale writer can be refused

    def apply(self, edits: "list[Edit] | tuple[Edit, ...]", ids: Ids, label: str | None = None) -> "Document":
        if not edits:
            raise EditError("There is nothing to change.")
        project = self.project
        for e in edits:
            project = e.apply(project, ids)
        step = Step(label or edits[0].label, self.project, self.revision + 1)
        return replace(self, project=project, past=(self.past + (step,))[-LIMIT:], future=(), revision=self.revision + 1)

    @property
    def can_undo(self) -> str | None:
        """The label of the step undo would take back, if any."""
        return self.past[-1].label if self.past else None

    @property
    def can_redo(self) -> str | None:
        return self.future[0].label if self.future else None

    def undo(self) -> "Document":
        if not self.past:
            raise EditError("There is nothing to undo.")
        step = self.past[-1]
        return replace(self, project=step.project, past=self.past[:-1], future=(Step(step.label, self.project, step.n),) + self.future,
                       revision=self.revision + 1)

    def redo(self) -> "Document":
        if not self.future:
            raise EditError("There is nothing to redo.")
        step = self.future[0]
        return replace(self, project=step.project, past=self.past + (Step(step.label, self.project, step.n),), future=self.future[1:],
                       revision=self.revision + 1)
