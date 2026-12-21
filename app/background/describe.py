"""What each job in line is, read from its graph once (queue.describe): a long queue's totals, duplicates and time
left then come from the database's sums. Read in small rounds with a rest twice as long as each round between them:
reading workflows is Python's own work, and the server's requests share its time, so they are never kept waiting
for more than a moment. What was kept of jobs no longer in line is let go now and then."""
import time

from .. import db, events, queue, workers

ROUND = 50   # jobs read a round (a few tens of milliseconds)
SHARE = 2.0  # the rest after a round, as a multiple of the round's own time: a third of the time at most
_forgot = 0.0
said = events.throttled("jobs.read", 3.0)


def _run() -> None:
    global _forgot
    c = db.connect()
    while True:
        t = time.monotonic()
        if not queue.describe(c, ROUND):
            break
        said()  # the waiting jobs' cards are there now: a gallery showing them reads them
        time.sleep(max(0.05, SHARE * (time.monotonic() - t)))
    if time.time() - _forgot > 600:
        _forgot = time.time()
        queue.forget(c)


worker = workers.Loop("describe", 2.0, _run)
