"""How long a process has done nothing at all: no processor time, and no thread running or waiting for a disk. Read from
/proc; where there is none, a process never counts as idle."""
import os
import time

TICKS = 1  # processor ticks a waiting process may use between two looks (its own waking up)


class Idle:
    def __init__(self, pid: int):
        self.pid, self.used, self.since = pid, -1, time.monotonic()

    def seconds(self) -> float:
        now = time.monotonic()
        seen = self._look()
        if seen is None:
            self.since = now
        else:
            used, busy = seen
            if busy or used > self.used + TICKS:
                self.used, self.since = used, now
        return now - self.since

    def _look(self) -> tuple[int, bool] | None:
        """(processor ticks used, whether a thread runs or waits for a disk)."""
        used, busy = 0, False
        try:
            for t in os.listdir(f"/proc/{self.pid}/task"):
                with open(f"/proc/{self.pid}/task/{t}/stat") as f:
                    fields = f.read().rpartition(")")[2].split()  # what follows the name, which may hold spaces
                busy |= fields[0] in "RD"
                used += int(fields[11]) + int(fields[12])
        except (OSError, IndexError, ValueError):
            return None
        return used, busy
