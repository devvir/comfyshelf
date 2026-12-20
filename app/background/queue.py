"""The queue: each engine handed its next job when it is free."""
from .. import context, db, jobqueue, monitor, workers

# the first engine's client stands for all the machine's engines (engines.some)
worker = workers.Loop("queue", 0.5, lambda: jobqueue.tick(db.connect(), context.comfy_client))
jobqueue.wake = worker.wake  # what queues a job asks for a round now, and goes on without waiting for it
monitor.ended = worker.wake  # a job ended on an engine: the engine is handed its next one now, not at the next half second
