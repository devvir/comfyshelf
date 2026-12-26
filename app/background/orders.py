"""What was asked for many files, made into jobs (app/orders)."""
from .. import orders, workers

worker = workers.Loop("orders", 5, orders.tick)  # by itself: after a restart, and for one that waits for an engine
orders.wake = worker.wake
