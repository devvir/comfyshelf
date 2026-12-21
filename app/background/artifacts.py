"""Artifacts nothing holds any more, let go every ten minutes (artifacts.sweep): a job's that failed or was
cancelled, or an image's deleted while ComfyShelf was not told."""
from .. import artifacts, context, db, workers


def _run() -> None:
    artifacts.sweep(db.connect(), context.settings)


worker = workers.Loop("artifacts", 600.0, _run)
