"""Pictures brought from a device for one task, let go once no task needs them (owned.spent): every hour."""
from .. import db, owned, workers


def _run() -> None:
    owned.spent(db.connect())


worker = workers.Loop("task_pictures", 3600.0, _run)
