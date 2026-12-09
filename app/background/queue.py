"""The queue: the engine handed the next job when it is free."""
from .. import context, db, jobqueue, workers

worker = workers.Loop("queue", 0.5, lambda: jobqueue.tick(db.connect(), context.comfy_client))
