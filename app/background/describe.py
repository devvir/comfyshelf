"""What each job in line is, read from its graph once (queue.describe): a long queue's totals, duplicates and time
left then come from the database's sums. A few hundred jobs a round, the first in line first, with a pause between
rounds, so a queue of a hundred thousand jobs is read over a few minutes without slowing the rest."""
import time

from .. import db, queue, workers

ROUND = 300  # jobs read a round
REST = 0.2   # seconds between rounds while jobs are left: the server answers requests meanwhile


def _run() -> None:
    c = db.connect()
    while queue.describe(c, ROUND):
        time.sleep(REST)


worker = workers.Loop("describe", 2.0, _run)
