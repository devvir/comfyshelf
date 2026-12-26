"""The plain in-process pieces: random ids, events handed to listeners, and threads for heavy work."""
import queue
import secrets
import threading
from concurrent.futures import ThreadPoolExecutor


class RandomIds:
    def new(self, prefix: str) -> str:
        return f"{prefix}_{secrets.token_hex(6)}"


class Broadcast:
    """Events to every listener. A listener is a queue; one that falls behind loses its oldest events."""

    def __init__(self, backlog: int = 1000):
        self.listeners: set[queue.Queue] = set()
        self.lock = threading.Lock()
        self.backlog = backlog

    def listen(self) -> queue.Queue:
        q: queue.Queue = queue.Queue(self.backlog)
        with self.lock:
            self.listeners.add(q)
        return q

    def stop(self, q: queue.Queue) -> None:
        with self.lock:
            self.listeners.discard(q)

    def publish(self, topic: str, data: dict) -> None:
        with self.lock:
            listeners = list(self.listeners)
        for q in listeners:
            try:
                q.put_nowait((topic, data))
            except queue.Full:
                try:
                    q.get_nowait()
                    q.put_nowait((topic, data))
                except (queue.Empty, queue.Full):
                    pass


class ThreadWorkers:
    """A pool per kind of work, so a preview is never queued behind an export."""

    def __init__(self, render: int = 1, analyse: int = 1, preview: int = 2):
        self.pools = {k: ThreadPoolExecutor(n, thread_name_prefix=f"reel-{k}") for k, n in
                      (("render", render), ("analyse", analyse), ("preview", preview))}

    def run(self, kind, work) -> None:
        self.pools[kind].submit(work)
