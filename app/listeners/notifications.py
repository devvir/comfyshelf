"""Notifications to phones and computers (app/notify.py): what each user chose to hear about."""
from __future__ import annotations

from .. import db, events, notify


@events.on("job.ended")
def job(e: events.Event) -> None:
    notify.job_ended(db.connect(), e.data["id"], e.data["state"], e.data.get("error"))


@events.on("queue.empty")
def queue(e: events.Event) -> None:
    notify.queue_done(db.connect(), e.profile, e.data["done"], e.data["failed"])


@events.on("download.ended")
def download(e: events.Event) -> None:
    notify.download_ended(e.data.get("user"), e.data["name"], e.data["state"], e.data.get("error"))


@events.on("engine.stopped")
def engine(_e: events.Event) -> None:
    notify.engine_stopped()


@events.on("queue.held")
def held(e: events.Event) -> None:
    if e.data.get("why"):
        notify.queue_held(e.data["why"])
