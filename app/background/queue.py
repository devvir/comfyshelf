"""The queue: each engine handed its next job when it is free."""
from .. import context, db, jobqueue, workers

# the first engine's client stands for all the machine's engines (engines.some)
worker = workers.Loop("queue", 0.5, lambda: jobqueue.tick(db.connect(), context.comfy_client))
jobqueue.wake = worker.wake  # what queues a job asks for a round now, and goes on without waiting for it
