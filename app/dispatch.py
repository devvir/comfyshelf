"""Which waiting job a free engine takes next (docs/multi-gpu.md, section 3). One function without side effects, so
every rule can be tested without an engine. For now the rules are: the first in line that this engine may take."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Job:
    id: str
    engine: str | None = None  # the engine it was (perhaps) already sent to: only that one takes it


@dataclass(frozen=True)
class Policy:
    window: int = 20  # how far down the line a job may be taken from


def pick(waiting: list[Job], engine: str, others: list[str], policy: Policy = Policy()) -> Job | None:
    """The job this engine takes: the first of the line's first `window` jobs not held for another engine."""
    del others  # what the other engines hold decides later rules (the models each has loaded)
    return next((j for j in waiting[:policy.window] if j.engine in (None, engine)), None)
