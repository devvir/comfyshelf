"""A film follows its scenes (app/films.py): one that has its video, or whose job started or ended, is said to the pages
that show the film, and the film is joined once every scene is there."""
from __future__ import annotations

from .. import db, events, films


def _said(job: str | None) -> bool:
    r = job and db.connect().execute("SELECT f.* FROM film_scenes s JOIN films f ON f.id = s.film WHERE s.job = ?", (job,)).fetchone()
    if r:
        films.changed(r)
    return bool(r)


@events.on("image.arrived")
def arrived(e: events.Event) -> None:
    if _said(e.data.get("job")):
        films.wake()


@events.on("job.started")
def started(e: events.Event) -> None:
    _said(e.data.get("id"))


@events.on("job.ended")
def ended(e: events.Event) -> None:
    _said(e.data.get("id"))
