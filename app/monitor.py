"""Live state of the task ComfyUI is running, from its websocket.

ComfyUI sends step progress and sampler previews only to the client that queued the task. This listens with
the client id the app queues with ("comfyshelf-..."), and ComfyShelf's engine sends every task's events to that
id too (engine/comfyshelf_live), so every task shows node, step, speed and previews, wherever it was queued.
Against another ComfyUI, tasks queued elsewhere only show up in the queue.
"""
from __future__ import annotations

import json
import logging
import threading
import time
from collections.abc import Callable

from websockets.sync.client import connect
from . import shelf_token

log = logging.getLogger("comfyshelf.monitor")
PREVIEW_TEXT = 3                  # binary event: 4 bytes type, 4 bytes length of the node's id, the id, the text so far
PREVIEW_IMAGE = 1                 # binary event: 4 bytes type, 4 bytes format (1 JPEG, 2 PNG), image
FORMATS = {1: "image/jpeg", 2: "image/png"}
ENDED_AFTER = 0.1                 # seconds after a job's end that the queue is asked for its next round (ended)


def _nobody() -> None:
    pass


ended: Callable[[], None] = _nobody  # a job ended on an engine: the queue's worker woken (background/queue.py)


# told when a job moved on (a step, a node, a preview frame): (the monitor, the job's id). live.py sends it to the pages
listener: Callable[["Monitor", str], None] | None = None
# told when the engine's log has new lines: (the monitor). The engine log window reads the log then, not on a timer
log_listener: Callable[["Monitor"], None] | None = None
# told when the engine answers again after it did not (a restart, a build): (the monitor)
back_listener: Callable[["Monitor"], None] | None = None
text_listener: Callable[[str, str, int], None] | None = None  # a job, the text it has written so far, and how many tokens


class Monitor:
    name = "monitor"

    def __init__(self, url: str, client_id: str, ws_url: str | None = None, lost: Callable[[], None] | None = None, engine: str = ""):
        self.client_id = client_id
        self.engine = engine  # its engine's id (gpu0...): the log it says is that engine's
        self.url = url
        self.lost = lost  # called when the connection to the engine drops: it stopped, or is restarting
        self.ws_url = (ws_url or self._ws(url)) + f"?clientId={client_id}"
        self.lock = threading.Lock()
        self._told: set[str] = set()  # jobs whose end the queue was told of (ended): once each
        self.connected = False
        self.heard = 0.0       # when the engine last said anything here (a step, a node, a preview, a log line): a sign that it works
        self.connected_at = 0.0
        self.error: str | None = None
        self.task: dict | None = None    # the running task of ours: prompt_id, started, node, value, max, steps
        self.frame: dict | None = None   # latest preview: n, prompt_id, mime, data
        self.frames = 0
        self.runs: dict[str, dict] = {}  # the canvas's jobs (and any other) by prompt_id: nodes done, their outputs, an error
        self._stop = threading.Event()
        self._moved = threading.Event()  # another address: drop the connection, connect there
        self._down = False               # a try to connect failed since the last connection: the next one is a return

    @staticmethod
    def _ws(url: str) -> str:
        return url.rstrip("/").replace("http", "ws", 1) + "/ws"

    def set_url(self, url: str) -> None:
        self.url = url
        self.ws_url = self._ws(url) + f"?clientId={self.client_id}"
        self._moved.set()

    def start(self) -> None:
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="comfy-monitor", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        self._moved.set()
        if getattr(self, "_thread", None):
            self._thread.join(10)

    def status(self) -> dict:
        with self.lock:
            return {"name": self.name, "kind": "connection", "alive": bool(getattr(self, "_thread", None) and self._thread.is_alive()),
                    "connected": self.connected, "error": self.error}

    def _run(self) -> None:
        wait = 1.0
        while not self._stop.is_set():
            self._moved.clear()
            try:
                with connect(self.ws_url, open_timeout=5, max_size=2 ** 25, additional_headers=shelf_token.headers()) as ws:
                    with self.lock:
                        self.connected, self.error, self.connected_at = True, None, time.time()
                    wait = 1.0
                    self._logs_on()
                    if self._down:
                        self._down = False
                        if back_listener:
                            back_listener(self)
                    while not self._stop.is_set() and not self._moved.is_set():
                        try:
                            msg = ws.recv(timeout=1)
                        except TimeoutError:
                            continue
                        self.heard = time.time()
                        if isinstance(msg, bytes):
                            self._binary(msg)
                        else:
                            self._event(json.loads(msg))
            except Exception as e:  # ComfyUI down or restarting: try again, slower and slower
                self._down = True
                with self.lock:
                    was, self.connected, self.error, self.task = self.connected, False, str(e) or type(e).__name__, None
                if was and self.lost:
                    self.lost()
                self._moved.wait(wait)
                wait = min(wait * 2, 5)  # the engine is close by: back soon after it restarts

    def _run_event(self, kind: str, d: dict) -> None:
        """What each node of a job did, for the canvas (the last 50 jobs)."""
        pid = d.get("prompt_id")
        if not pid or kind not in ("execution_start", "execution_cached", "executing", "executed", "execution_error",
                                   "execution_success", "execution_interrupted"):
            return
        r = self.runs.get(pid)
        if r is None:
            r = self.runs[pid] = {"done": [], "outputs": {}, "node": None, "error": None, "finished": False}
            for old in list(self.runs)[:-50]:
                del self.runs[old]
        if kind == "execution_cached":
            r["done"] += [str(n) for n in d.get("nodes") or []]
        elif kind == "executing":
            if r["node"]:
                r["done"].append(r["node"])
            r["node"] = str(d["node"]) if d.get("node") is not None else None
            if d.get("node") is None:
                r["finished"] = True
        elif kind == "executed":
            r["outputs"][str(d.get("node"))] = d.get("output") or {}
        elif kind == "execution_error":
            r.update(error={"node": str(d.get("node_id")), "type": d.get("node_type"), "message": d.get("exception_message")},
                     finished=True, node=None)
        elif kind in ("execution_success", "execution_interrupted"):
            r.update(finished=True, node=None)
        if r["finished"] and pid not in self._told:
            self._told = {*list(self._told)[-50:], pid}
            # the queue's next round now, not at its next half second: the engine is free. A moment later, since
            # ComfyUI says a job ended just before it writes the job's history, which the round settles it from
            threading.Timer(ENDED_AFTER, lambda: ended()).start()

    def run(self, prompt_id: str) -> dict | None:
        with self.lock:
            r = self.runs.get(prompt_id)
            return {**r, "done": list(dict.fromkeys(r["done"])), "outputs": dict(r["outputs"])} if r else None

    def _logs_on(self) -> None:
        """The engine asked to send its new log lines over this connection too (ComfyUI's logs subscription): said
        to the pages as engine.log. An engine without it (another ComfyUI) is simply not followed."""
        if log_listener is None:
            return
        import urllib.request
        body = json.dumps({"clientId": self.client_id, "enabled": True}).encode()
        req = urllib.request.Request(self.url.rstrip("/") + "/internal/logs/subscribe", data=body, method="PATCH",
                                     headers={"Content-Type": "application/json", **shelf_token.headers()})
        try:
            urllib.request.urlopen(req, timeout=5).close()
        except Exception as e:  # noqa: BLE001 - its log is read when the window opens, as before
            log.debug("the engine's log is not followed: %s", e)

    def _event(self, m: dict) -> None:
        if m.get("type") == "logs":
            if log_listener:
                log_listener(self)
            return
        moved = self._take(m)
        if moved and listener:
            listener(self, moved)

    def _take(self, m: dict) -> str | None:
        """An engine message taken in; the job it moved on (a node, a step), if any."""
        kind, d = m.get("type"), m.get("data") or {}
        now = time.time()
        with self.lock:
            self._run_event(kind, d)
            t = self.task
            pid = d.get("prompt_id")
            if kind == "execution_start" or (pid and kind in ("executing", "progress") and (t is None or t["prompt_id"] != pid)
                                              and not (kind == "executing" and d.get("node") is None)):
                # a new task (or one already running when we connected)
                t = self.task = {"prompt_id": pid, "started": now, "node": None, "value": 0, "max": 0, "steps": []}
                self.frame = None  # never show the previous task's picture for this one
            if t is None or (pid and pid != t["prompt_id"]):
                return None
            if kind == "executing":
                if d.get("node") is None:   # the task is over
                    self.task = None
                    return None
                t.update(node=str(d["node"]), value=0, max=0, steps=[])
                return t["prompt_id"]
            elif kind == "progress":
                node = str(d.get("node")) if d.get("node") is not None else t["node"]
                if node != t["node"] or d.get("value", 0) < t["value"]:
                    t.update(node=node, steps=[])
                t.update(value=d.get("value", 0), max=d.get("max", 0))
                t["steps"] = (t["steps"] + [(now, t["value"])])[-12:]
                return t["prompt_id"]
            elif kind in ("execution_success", "execution_error", "execution_interrupted"):
                self.task = None
            return None

    def _text(self, b: bytes) -> None:
        with self.lock:
            t = self.task
            if t is None:
                return
            pid, tokens = t["prompt_id"], t["value"]
        if text_listener:
            text_listener(pid, b[8 + int.from_bytes(b[4:8], "big"):].decode("utf-8", "replace"), tokens)

    def _binary(self, b: bytes) -> None:
        if len(b) >= 8 and int.from_bytes(b[:4], "big") == PREVIEW_TEXT:
            return self._text(b)
        if len(b) < 8 or int.from_bytes(b[:4], "big") != PREVIEW_IMAGE:
            return
        with self.lock:
            if self.task is None:
                return
            self.frames += 1
            pid = self.task["prompt_id"]
            self.frame = {"n": self.frames, "prompt_id": pid,
                          "mime": FORMATS.get(int.from_bytes(b[4:8], "big"), "image/jpeg"), "data": b[8:]}
        if listener:
            listener(self, pid)

    def snapshot(self, of: str | None = None) -> dict:
        """What the page shows: the node, step x/y, seconds per step, time left on this node. of: a job's id, for
        that job's task only (several engines: engines.Monitors)."""
        with self.lock:
            t = self.task
            out = {"connected": self.connected, "error": self.error, "task": None}
            if t:
                st = t["steps"]
                per = (st[-1][0] - st[0][0]) / (st[-1][1] - st[0][1]) if len(st) > 1 and st[-1][1] > st[0][1] else None
                out["task"] = {"prompt_id": t["prompt_id"], "node": t["node"], "value": t["value"], "max": t["max"],
                               "elapsed": time.time() - t["started"], "sec_per_step": per,
                               "left": per * (t["max"] - t["value"]) if per and t["max"] else None,
                               "frame": self.frame["n"] if self.frame else None}
            if of and out["task"] and out["task"]["prompt_id"] != of:
                out["task"] = None
            return out

    def latest_frame(self, prompt_id: str | None) -> dict | None:
        with self.lock:
            f = self.frame
            return f if f and prompt_id and f["prompt_id"] == prompt_id else None
