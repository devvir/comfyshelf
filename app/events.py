"""Events: what happened (an image arrived, a job ended...), by name, for whoever wants to react to it.

Code that makes something happen emits its event once the change is saved (after the commit), and knows nothing of
who listens. Code that reacts listens, in a file of its own in app/listeners/ (found by name, like the routes):

    from app import events

    @events.on("image.arrived")
    def tag_it(e: events.Event) -> None:
        ...  # e.name, e.profile (the space it happened in, if any), e.data (as EVENTS says)

Listeners run one at a time on the events thread, never on the emitter's: a slow or failing listener (logged)
neither slows nor breaks the scan, the queue or the request that emitted. The page receives the events of the
space it shows as a stream (/api/events, web/src/lib/events.ts).
"""
from __future__ import annotations

import asyncio
import collections
import contextvars
import importlib
import logging
import pkgutil
import queue
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

log = logging.getLogger("comfyshelf.events")

# every event, and what its data holds; emitting one not listed here is a mistake (it raises)
EVENTS: dict[str, str] = {
    "image.arrived": "A new image is in the library. id, sha, prompt_hash, gen_sig, job (the job of the queue that made it, when one did).",
    "image.moved": "Images' files are somewhere else now (filed, or found moved). ids.",
    "image.changed": "Images were given something: stars, a collection, tags, an attribute. ids, what (the attribute's id).",
    "image.gone": "Images left the library. ids, how: trashed, deleted (for good: shas and their jobs too), missing, moved (to another space: app/spaces.py), or replaced (another picture in its file). was: [card, waiting card] for a job back in line.",
    "image.restored": "Images came back from the trash. ids.",
    "owned.changed": "An extension's own pictures changed in a space (app/owned.py): one kept, taken, made or dropped. owner (the extension's id). job, id: for one a job made, the job and the picture.",
    "image.followed": "An image was made from another, which it now stands for (an enhancement, an extension, a template's result): what shows the other one shows this one. was, now (image ids).",
    "artifact.kept": "Pictures were kept as artifacts of the images of these jobs (artifacts.py). jobs.",
    "artifact.deleted": "Artifacts of these jobs were deleted (artifacts.py: the user trimmed an image's history). jobs.",
    "texts.changed": "What ComfyShelf tells a model was changed in the space (app/texts).",
    "prompt.rewritten": "The prompt helper's language model answered a rewrite, or could not (app/prompting). id.",
    "prompt.progress": "A language model wrote on (app/prompting/peek.py). id, tokens, text (all of it so far). About once a second.",
    "output.changed": "The output folder's state changed (output_folder.py): its drive came or went, a new file waits for it, or its setting is being applied. reachable: whether files can be filed into it now, when that is what changed.",
    "machine.disks": "The disks ComfyShelf uses changed (disks.py). disks: [{holds, total, free}], fullest first.",
    "machine.load": "The machine's load was read (machine.py). cpu (0-100), ram_used, ram_total, swap_used, swap_total (bytes).",
    "job.queued": "Jobs were added to the queue. ids.",
    "order.done": "What was asked for many files is all in the queue, or stopped (app/orders). user, of (images, videos, files), sent (jobs), skipped, failed, reasons.",
    "jobs.read": "Waiting jobs were read: their cards (the gallery's Queued) and their summaries are there.",
    "image.queued": "Jobs started: the images they are making are in the gallery (placeholders.py). ids; was: [waiting card, new card] for each.",
    "job.started": "The engine started a job. id.",
    "job.progress": "A running job moved on: a node, a step, a preview frame. id, progress (node, node_title, stage, value, max, elapsed, sec_per_step, left, frame). At most a few a second.",
    "queue.changed": "The queue's order, its pins or its pause changed (not a job added or ended: job.queued, job.ended).",
    "queue.held": "The queue stopped handing out jobs for want of disk space, or goes on again (room.py). why: a sentence, None when it goes on.",
    "download.progress": "A model download moved on. id, done, total. About once a second.",
    "download.paused": "A model download was paused: it stopped, and what it fetched is kept. id, done, total.",
    "build.changed": "The engine's build moved on or ended (the builder, app/manager.py): GET /api/manager/build says where it stands.",
    "extensions.changed": "The containers an extension brings were set up, or could not be (app/containers.py): GET /api/extensions says how each is.",
    "engine.log": "An engine said something new in its log (its console). engine: its id (gpu0...). Twice a second at most.",
    "identify.changed": "Identifying the installed models at Civitai moved on or ended (app/explore/mine.py): GET /api/explore/identify says where it stands.",
    "scan.changed": "The scan or the move (app/jobs.py) moved on or ended: GET /api/jobs says where it stands.",
    "models.told": "Model files were read, and some are something else than was known: their family, or what they make.",
    "archive.changed": "The model folders changed: a move asked for, done, failed, a folder reached, lost or set. progress: the move under way (rel, action, done, total), about once a second. moved: the model a move just finished with.",
    "queue_import.changed": "Bringing another ComfyUI's queue moved on or ended (app/queue_import.py): its state route says where it stands.",
    "job.ended": "A job ended. id, state: done, failed or cancelled, error. card: the id its card had, for one cancelled while it waited.",
    "queue.empty": "The queue ran out of jobs. done, failed (how many since it was last empty).",
    "download.started": "A model download began. name, user.",
    "download.ended": "A model download ended. name, state: done, failed or cancelled, error, user.",
    "import.changed": "The import of another ComfyShelf moved on (app/importing): GET /api/import says where it stands. user (root).",
    "engine.stopped": "The engine stopped answering, with nothing meant to stop it.",
    "engine.back": "An engine answers again (after a build, a restart or a stop). engine: its id.",
    "engine.nodes": "What an engine offers changed (its nodes, their lists), read after it came back, or late (it was busy). engine: its id, when one is known.",
}


THEIRS = "x."  # an extension's own events: x.<extension>.<what>

# the page (one tab) whose request made it happen, from its X-Client header (web.py): a page told of its own change
# knows it is its own (it showed it already)
origin: contextvars.ContextVar[str | None] = contextvars.ContextVar("origin", default=None)


@dataclass(frozen=True)
class Event:
    name: str
    profile: int | None = None              # the space it happened in (None: everyone's, like the engine)
    data: dict[str, Any] = field(default_factory=dict)
    at: float = field(default_factory=time.time)
    origin: str | None = None               # the page whose request made it happen, if one did


Listener = Callable[[Event], None]
_listeners: dict[str, list[Listener]] = {}
_queue: queue.Queue[Event | threading.Event] = queue.Queue()  # a threading.Event: set once what came before is handled
_streams: set[tuple[asyncio.AbstractEventLoop, asyncio.Queue, Callable[[Event], bool]]] = set()
_recent: collections.deque[Event] = collections.deque(maxlen=1000)  # the last ones, for a page whose stream opens a moment after it read what it shows (stream)
_offering = threading.Lock()  # held while an event is put there and sent to the streams, and while a stream is added: each has it once
PASSING = {"job.progress", "machine.load", "engine.log", "download.progress", "prompt.progress"}  # said again and again: a page needs only the next one
_lock = threading.Lock()
_thread: threading.Thread | None = None


def on(name: str) -> Callable[[Listener], Listener]:
    """A listener for an event (a decorator)."""
    if name not in EVENTS and not name.startswith(THEIRS):
        raise ValueError(f"no such event: {name}")

    def add(fn: Listener) -> Listener:
        _listeners.setdefault(name, []).append(fn)
        return fn
    return add


def forget(module: str) -> None:
    """The listeners a module of code added, taken off: it is about to be run again, or is gone."""
    for name, fns in _listeners.items():
        _listeners[name] = [fn for fn in fns if not f"{getattr(fn, '__module__', '')}.".startswith(module + ".")]


def _known(event: str) -> None:
    if event not in EVENTS and not event.startswith(THEIRS):
        raise ValueError(f"no such event: {event}")


def emit(event: str, profile: int | None = None, /, **data: Any) -> None:
    """That something happened (once it is saved). Returns at once: the listeners run on the events thread."""
    _known(event)
    _start()
    _queue.put(Event(event, profile, data, origin=origin.get()))


def throttled(event: str, every: float = 0.5, profile: int | None = None, **data: Any):
    """A way to say an event that comes in bursts (a scan's progress, its log): said at once, then at most once per
    `every` seconds; the last one of a burst is always said. data: what every one of them says."""
    lock, last, later = threading.Lock(), [0.0], [None]

    def say():
        with lock:
            later[0] = None
            last[0] = time.monotonic()
        emit(event, profile, **data)

    def go() -> None:
        with lock:
            wait = last[0] + every - time.monotonic()
            if wait > 0:
                if later[0] is None:
                    t = later[0] = threading.Timer(wait, say)
                    t.daemon = True
                    t.start()
                return
        say()
    return go


class Batch:
    """Events gathered while a transaction is open, emitted once it is committed (flush), or dropped."""

    def __init__(self) -> None:
        self.held: list[tuple[str, int | None, dict]] = []

    def add(self, event: str, profile: int | None = None, /, **data: Any) -> None:
        _known(event)
        self.held.append((event, profile, data))

    def flush(self) -> None:
        held, self.held = self.held, []
        for name, profile, data in held:
            emit(name, profile, **data)


def _start() -> None:
    global _thread
    with _lock:
        if _thread is None or not _thread.is_alive():
            _thread = threading.Thread(target=_run, daemon=True, name="events")
            _thread.start()


def _run() -> None:
    from . import db
    opened = db._path
    while True:
        e = _queue.get()
        if isinstance(e, threading.Event):
            e.set()
            continue
        if db._path != opened:  # another database opened since (tests): this thread's connection is to the old one
            db._local.__dict__.clear()
            opened = db._path
        for fn in list(_listeners.get(e.name, [])):
            try:
                db.owned(fn)(e)  # what a failed listener half-wrote is undone, not left for the next one to commit
            except Exception:  # one listener failing must not keep the event from the others
                log.exception("listener %s for %s", getattr(fn, "__qualname__", fn), e.name)
        with _offering:
            if e.name not in PASSING:
                _recent.append(e)
            for loop, q, wants in list(_streams):
                if wants(e):
                    try:
                        loop.call_soon_threadsafe(_offer, q, e)
                    except RuntimeError:  # its loop is closed: the page went away
                        _streams.discard((loop, q, wants))


KEPT_S = 60  # how far back a page is told what it missed: longer than a page takes to open
RESYNC = "hello"  # sent to a page in place of events it could not be given: it reads again what it shows


def _offer(q: asyncio.Queue, e: Event) -> None:
    """An event for a page. A page too far behind (a thousand waiting) is not sent some and not others: what
    waits is dropped and it is told to read everything again, once."""
    if q.full():
        while not q.empty():
            q.get_nowait()
        q.put_nowait(Event(RESYNC, e.profile))
        return
    q.put_nowait(e)


def drain(timeout: float = 5.0) -> None:
    """Wait until every event emitted so far has been handled (tests)."""
    done = threading.Event()
    _start()
    _queue.put(done)
    done.wait(timeout)


def stream(wants: Callable[[Event], bool], since: float = 0) -> tuple[asyncio.Queue, Callable[[], None]]:
    """The events a page is sent (wants: those of its space), and how to stop. since: when the page began to read
    what it shows (time.time()). What happened from then on comes first: a job that ended after the page read the
    queue, and before its stream opened, would be shown as running for ever."""
    _start()
    loop, q = asyncio.get_running_loop(), asyncio.Queue(maxsize=1000)
    entry = (loop, q, wants)
    since = max(since, time.time() - KEPT_S) if since else 0
    with _offering:
        missed = [e for e in _recent if e.at >= since] if since else []
        if since and len(_recent) == _recent.maxlen and _recent[0].at >= since:  # more than are kept
            missed = [Event(RESYNC)]
        for e in missed:
            if e.name == RESYNC or wants(e):
                q.put_nowait(e)
        _streams.add(entry)
    return q, lambda: _streams.discard(entry)


def load() -> None:
    """The listeners in app/listeners/, each module once."""
    from . import listeners
    for m in pkgutil.iter_modules(listeners.__path__):
        if not m.name.startswith("_"):
            importlib.import_module(f"{listeners.__name__}.{m.name}")
