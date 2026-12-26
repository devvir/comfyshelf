"""A model a job loads from the store is copied back once the job has it in memory (archive.loaded): at the job's
first step, or when the job ends."""
from __future__ import annotations

from .. import archive, events


@events.on("job.progress")
def stepped(e: events.Event) -> None:
    p = e.data.get("progress") or {}
    if archive._loading and p.get("max") and p.get("value"):  # a step made: what the job loads is loaded
        archive.loaded(e.data.get("id"))


@events.on("job.ended")
def ended(e: events.Event) -> None:
    if archive._loading:
        archive.loaded(e.data.get("id"))
