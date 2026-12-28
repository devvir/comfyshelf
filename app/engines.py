"""The engines: one ComfyUI for each card, each running one job at a time (notes/multi-gpu.md). The queue hands every
free engine its next job (jobqueue.tick, dispatch.pick). A machine with one card has one engine, and nothing here
changes how it behaves.

An engine that keeps failing jobs for its own reasons (it ran out of memory, it restarted in the middle of a job) is
set aside for a while: a broken engine ends jobs fastest, and would otherwise be handed most of the queue. The only
engine of a machine is never set aside, as there is nowhere else for its jobs to go."""
from __future__ import annotations

import os
import re
import threading
import time
from dataclasses import dataclass, field

from . import comfy

FAILS_IN_A_ROW = 3     # an engine's own failures, one after the other, before it is set aside (the setting's default)
ASIDE_SECONDS = 60.0   # how long it is left alone before it is tried again (the setting's default)


def limits() -> tuple[int, float]:
    """(failures in a row before an engine is set aside, seconds it is left alone): root's settings."""
    try:
        from . import prefs
        p = prefs.now().comfy.cards
        return p.fails, float(p.aside)
    except Exception:  # noqa: BLE001 - no settings yet (the command line, a test without a database)
        return FAILS_IN_A_ROW, ASIDE_SECONDS


SILENT_SECONDS = 30.0  # an engine not answering for this long lets go of a job it may have been sent

# a job's error that says the engine could not do it (another engine might): the card's memory, the device itself
_ITS_OWN = re.compile(r"out of memory|\boom\b|alloc|device lost|device-side|UR_RESULT|level.zero|program was built for \d+ device|build program log|cuda error|hip error", re.I)
_MEMORY = re.compile(r"out of memory|\boom\b|alloc", re.I)  # of those: the card's memory was short


@dataclass
class Engine:
    id: str                       # gpu0, gpu1...: what a job's row keeps (queue.engine)
    client: comfy.Client
    label: str = ""               # the card's name, as people see it
    monitor: object | None = None  # its live side (monitor.Monitor): progress and previews
    failed: int = 0               # its own failures in a row
    aside_until: float = 0.0
    silent_since: float = 0.0     # 0: answering
    stuck_times: int = 0          # times in a row it got stuck with no job ended well in between. Twice: restarting it did not help, and it is left alone until root starts it
    stuck_since: float = 0.0      # 0: working. Else: it stopped working on a job and did not obey (jobqueue._stuck); left alone until it has been restarted
    why: str = ""                 # why it is set aside, in a sentence
    models: frozenset[str] | None = None  # the models it has loaded (those of the last job it took); None: not known yet
    room: int | None = None       # bytes a job can have on its card now (free, plus what the engine holds); None: not known
    free: int | None = None       # bytes free on its card now
    total: int | None = None      # the card's memory
    peak: int | None = None       # the most the job it last ran took
    own: int = 0                  # bytes of its card's memory its own process holds
    card_wide: bool = False       # free is the whole card's, other programs' use included
    ram: int | None = None        # bytes of the machine's memory its process holds; None: the engine does not say
    waits: bool = False           # idle with jobs it may take, none of which the machine's memory has room for now
    waits_for: str | None = None  # then, the job it waits for (that job's words say so: jobqueue._waits_said)
    job_ram: int = 0              # the most of the machine's memory its process was seen to hold while running its job (jobqueue learns it)
    loading_until: float = 0.0    # until when the job it was handed may still be reading its models into memory (jobqueue: what it will take is kept for it till then)
    job_ram_at: str | None = None # the job's node that ran when its process held the most (the engine says, comfyshelf_live/state.py)
    job_node: str | None = None   # the node its job is at, as the engine says (None: not said, or no job)
    job_steps: list = field(default_factory=list)  # the job's steps so far, as the engine says them (steps.py)
    short: str | None = None      # the models of the last job that ran out of memory on it (no card had more room)
    probe_at: float = 0.0         # while not answering: when it is asked again, beside the queue (probe)
    probing: bool = False
    looking: bool = False         # look_later: being asked on a thread of its own
    heard: float = 0.0            # when it last answered

    @property
    def aside(self) -> bool:
        return time.time() < self.aside_until

    def answered(self) -> None:
        self.silent_since, self.heard = 0.0, time.time()

    def silent(self) -> float:
        """Not answering: for how many seconds."""
        self.silent_since = self.silent_since or time.time()
        return time.time() - self.silent_since

    def fine(self) -> None:
        """A job ended well on it."""
        self.failed, self.why, self.short, self.stuck_times = 0, "", None, 0

    def ran_short(self, models: str, why: str, alone: bool) -> None:
        """A job ran out of memory here, and no card has more room. That is the job's failure when the job before it
        failed the same way with the same models (twenty seeds of a workflow too big for any card must not set the
        cards aside), and the engine's when jobs of different models fail one after the other."""
        if models != self.short:
            self.fault(why, alone)
        self.short = models

    def fault(self, why: str, alone: bool) -> None:
        """A failure of its own. alone: it is the machine's only engine, which is never set aside."""
        fails, seconds = limits()
        self.failed += 1
        if self.failed >= fails and not alone:
            self.aside_until, self.failed, self.why = time.time() + seconds, 0, why


SHARED = "all"            # the id of the engine that sees every card (queue.engine of a job given all of them)
EVERY = "Every card"      # that engine's name, as people see it


def shared_url() -> str | None:
    """The address of the engine that sees every card (./shelf writes ENGINE_ALL_URL on a machine with several)."""
    return os.environ.get("ENGINE_ALL_URL", "").strip() or None


SIDE = re.compile(r"side-(\d+)-(\d+)")  # a side engine's id (./shelf's service): side-CARD-NUMBER


def side_urls() -> list[tuple[str, str]]:
    """The side engines ./shelf wrote (SIDE_URLS: side-1-1=http://..., ...): (id, address), in its order."""
    out = []
    for part in os.environ.get("SIDE_URLS", "").split(","):
        name, _, url = part.strip().partition("=")
        if SIDE.fullmatch(name) and url:
            out.append((name, url))
    return out


def side_of(eng_id: str) -> tuple[int, int] | None:
    """A side engine's card (from 1) and its number on that card; None for any other engine."""
    m = SIDE.fullmatch(eng_id or "")
    return (int(m[1]), int(m[2])) if m else None


def side_label(eng_id: str) -> str:
    card, n = side_of(eng_id) or (0, 0)
    return f"Side {n} of card {card}"


KNOWN = "engines_known"  # the setting: the cards the engines had when the app last started


def renumbered(c, cards: str) -> None:
    """An engine's id is its place in the list (gpu0, gpu1...). When root chooses other cards, an id names another card,
    or none: the stopped cards, the jobs root kept for a card (Run on) and the jobs held for one are let go, so no job
    waits for a card that is gone. cards: what tells the cards apart (./shelf's ENGINE_CARDS, else the addresses)."""
    from . import db
    was = db.get_setting(c, KNOWN)
    if was == cards:
        return
    if was is not None:
        db.set_setting(c, STOPPED, "")
        c.execute("UPDATE queue SET pin = NULL, engine = NULL WHERE state = 'waiting'")
    db.set_setting(c, KNOWN, cards)
    c.commit()


STOPPED = "engines_stopped"  # the setting: the engines root stopped (their ids), so the queue leaves them alone


def stopped(c) -> set[str]:
    """The engines root stopped (the Queue's and the Manager's Stop for one card)."""
    from . import db
    return {x for x in (db.get_setting(c, STOPPED) or "").split(",") if x}


def set_stopped(c, eng_id: str | None, on: bool) -> None:
    """One engine stopped by root, or started again (None: every one)."""
    from . import db
    now = stopped(c)
    now = (now | {eng_id} if on else now - {eng_id}) if eng_id else ({e.id for e in machine} if on and machine else set())
    db.set_setting(c, STOPPED, ",".join(sorted(now)))
    c.commit()


def service(index: int) -> str:
    """The Docker service of the engine at a place in the list (./shelf names them: engine, engine-2, engine-3...)."""
    return "engine" if index == 0 else f"engine-{index + 1}"


def name(eng: Engine, index: int, ask: bool = True) -> str:
    """The card's name as people see it: what the engine itself says its device is, with its number ("Arc Pro B70
    (2)"). Asked once, when the engine first answers; until then, and for an engine that names no device: "Card 2".
    ask=False: the name known, the engine not asked (a request: look_later asks it)."""
    if ask and not eng.label and not eng.silent_since:
        try:
            devices = (eng.client.get("/system_stats", cache_s=3600) or {}).get("devices") or []
            said = str(devices[0].get("name") or "") if devices else ""
        except Exception:  # noqa: BLE001 - not answering: asked again later
            said = ""
        said = re.sub(r"^\w+:\d+\s*", "", said).split(" : ")[0]  # "xpu:0 Intel(R) Arc(TM) Pro B70 Graphics" / "cuda:0 NVIDIA GeForce RTX 4070 : cudaMallocAsync"
        said = re.sub(r"\((R|TM)\)", "", said).replace("Intel ", "").replace("NVIDIA GeForce ", "").replace(" Graphics", "").strip()
        if said:
            eng.label = f"{said} ({index + 1})"
    return eng.label or f"Card {index + 1}"


def kind(engine_id: str | None) -> str | None:
    """The kind of card an engine has ("Arc Pro B70": its name without its number), on a machine with several
    engines; None with one engine, or while the engine has not named its device."""
    all_ = machine.all if machine else []
    if len(all_) < 2:
        return None
    if engine_id == SHARED:
        return EVERY  # a job on every card is timed apart: it says nothing of how long one card takes
    e = next((e for e in all_ if e.id == engine_id), None)
    return re.sub(r" \(\d+\)$", "", e.label) if e and e.label else None


def mixed() -> bool:
    """Does the machine have cards of different kinds?"""
    return len({kind(e.id) for e in (machine.all if machine else [])} - {None}) > 1


def look(eng: Engine, fresh: bool = False) -> None:
    """What the engine says it holds now (comfy.Client.state, asked at most once a second): its card's room, and
    that it holds nothing when it has let its models go (root freed its memory, another program needed the card)."""
    s = eng.client.state(fresh)
    if not s:
        eng.room = eng.free = eng.peak = eng.total = eng.ram = None
        eng.own, eng.card_wide = 0, False
        return
    card, loaded = s.get("card") or {}, s.get("loaded") or []
    held = sum(m.get("on_card") or 0 for m in loaded)
    eng.free, eng.peak, eng.total = card.get("free"), card.get("peak"), card.get("total")
    eng.room = eng.free + held if eng.free is not None else None
    own = card.get("own")  # (an engine built before it said this: what others take of its card is not known)
    eng.own, eng.card_wide = max(held, own or 0), bool(card.get("card_wide")) and isinstance(own, int)
    eng.ram = s.get("ram") if isinstance(s.get("ram"), int) else None
    if not loaded:
        eng.models = frozenset()


A_PROCESS = 2 ** 29  # what an engine takes of its card's memory beside what it says it holds (its driver's part)


def taken(eng: Engine, all_: Engines) -> int:
    """The bytes of an engine's card that programs other than ComfyShelf's engines take, as it was last looked at; 0
    where the card does not say. The card's side engines are ComfyShelf's: what they hold is not another program's."""
    if eng.free is None or eng.total is None or not eng.card_wide:
        return 0
    at = next((i for i, e in enumerate(all_) if e is eng), None)
    ours = [eng, *(e for e in all_.side or [] if at is not None and (side_of(e.id) or (0,))[0] == at + 1 and not e.silent_since)]
    return max(0, eng.total - eng.free - sum(e.own + A_PROCESS for e in ours))


def look_later(eng: Engine, index: int) -> None:
    """look and name, on a thread of its own: for a request that shows the cards as they are known and must not wait
    on an engine. What the engine says is there for the next request."""
    if eng.looking or eng.silent_since:
        return
    eng.looking = True

    def run() -> None:
        try:
            look(eng)
            name(eng, index)
        except Exception:  # noqa: BLE001 - not answering: the queue's worker notices and says so
            pass
        finally:
            eng.looking = False
    threading.Thread(target=run, daemon=True, name=f"look-{eng.id}").start()


def short_of_memory(error: str | None) -> bool:
    """Does a failed job's error say the card's memory was short?"""
    return bool(error and _MEMORY.search(error))


PROBE_SECONDS = 5.0  # how often an engine that is not answering is asked whether it is back


def probe(eng: Engine) -> None:
    """An engine that is not answering is asked whether it is back on a thread of its own, at most every few seconds.
    The queue skips it meanwhile: an engine that takes connections and never answers would otherwise hold up every
    tick, and every other card waiting for its next job."""
    if eng.probing or time.time() < eng.probe_at:
        return
    eng.probing, eng.probe_at = True, time.time() + PROBE_SECONDS

    def run() -> None:
        try:
            eng.client._req("GET", "/queue")
            eng.answered()
        except Exception:  # noqa: BLE001 - still not answering
            pass
        finally:
            eng.probing = False
    threading.Thread(target=run, daemon=True, name=f"probe-{eng.id}").start()


_BUILT = re.compile(r"^\s*(?:\w*Error: )?The program was built for \d+ devices?", re.I)


def plain(error: str) -> str:
    """An engine's error with a first line that says something, for what shows only that. Intel's driver opens a
    failure to compile one of the card's programs with "The program was built for 1 devices", and says why below."""
    if not _BUILT.search(error):
        return error
    lines = [x.strip() for x in error.splitlines()[1:]]
    why = next((x for x in reversed(lines) if x and not x.lower().startswith("build program log")), "")
    return f"The card's driver could not compile one of its programs.{' ' + why if why else ''}\n{error}"


def its_own(error: str | None) -> bool:
    """Does a failed job's error say the engine could not do it, and not that the job is wrong?"""
    return bool(error and _ITS_OWN.search(error))


@dataclass
class Engines:
    """The machine's engines, in order (the first is the one everything that is not a job asks: nodes, models)."""
    all: list[Engine] = field(default_factory=list)
    shared: Engine | None = None  # one more engine that sees every card, for a job given all of them (speed.py); not one of all
    side: list[Engine] = field(default_factory=list)  # small engines beside the cards' for quick jobs (side.py); not of all

    def __iter__(self):
        return iter(self.all)

    def __len__(self) -> int:
        return len(self.all)

    @property
    def first(self) -> Engine:
        return self.all[0]

    def of(self, row) -> Engine:
        """The engine a job runs on (its row's engine; a job from before engines were counted: the first)."""
        eid = (row or {}).get("engine") if isinstance(row, dict) else None
        if eid == SHARED and self.shared is not None:
            return self.shared
        return next((e for e in [*self.all, *self.side] if e.id == eid), self.all[0])


class Monitors:
    """Every engine's live side, asked as one (monitor.Monitor's own questions): a job's progress and frames are with
    the engine that runs it. A worker (workers.Worker) like the one monitor it stands for."""

    name = "monitor"

    def __init__(self, all_: Engines):
        self.all = all_

    def _each(self):
        return [e.monitor for e in [*self.all, *([self.all.shared] if self.all.shared else []), *self.all.side] if e.monitor is not None]

    def start(self) -> None:
        for m in self._each():
            m.start()

    def stop(self) -> None:
        for m in self._each():
            m.stop()

    def status(self) -> dict:
        """As one monitor's: alive and connected when every engine's is, the first error any has."""
        each = [m.status() for m in self._each()]
        return {"name": self.name, "kind": "connection", "alive": bool(each) and all(s.get("alive") for s in each),
                "connected": bool(each) and all(s.get("connected") for s in each),
                "error": next((s.get("error") for s in each if s.get("error")), None)}

    def run(self, prompt_id: str) -> dict | None:
        return next((r for r in (m.run(prompt_id) for m in self._each()) if r), None)

    def latest_frame(self, prompt_id: str | None) -> dict | None:
        return next((f for f in (m.latest_frame(prompt_id) for m in self._each()) if f), None)

    def snapshot(self, of: str | None = None) -> dict:
        """As a monitor's: connected, and the task at work. of: a job's id, for that job's task (None when no engine
        is at it); without it, the first engine's that is at work. tasks: every engine's."""
        snaps = [m.snapshot() for m in self._each()]
        tasks = [s["task"] for s in snaps if s.get("task")]
        task = next((t for t in tasks if t["prompt_id"] == of), None) if of else (tasks[0] if tasks else None)
        return {"connected": any(s.get("connected") for s in snaps), "error": next((s.get("error") for s in snaps if s.get("error")), None),
                "task": task, "tasks": tasks}


def share_answers(all_: Engines) -> None:
    """What ComfyUI's nodes are is the same on every card's engine of a machine (one image, one models folder): an
    engine that does not answer leaves the question to another (comfy.Client._ask). Said once, of the machine's
    engines (context.py)."""
    for e in all_.all:
        e.client.others = lambda e=e: [o.client for o in all_.all if o is not e and not o.silent_since]


def some(given) -> Engines:
    """Engines, from what a caller has: the engines themselves, or one client (the app's first engine, which stands
    for all of them; or a test's own)."""
    if isinstance(given, Engines):
        return given
    if isinstance(given, Engine):
        return Engines([given])
    if machine is not None and any(e.client is given for e in machine):
        return machine  # one of the machine's engines: a job may be on any of them, so all are asked
    known = _single.get(id(given))
    if known is None or known.client is not given:
        _single.clear()  # one at a time is kept: a client is one process's engine
        known = _single.setdefault(id(given), Engine("gpu0", given))
    return Engines([known])


_single: dict[int, Engine] = {}
machine: Engines | None = None  # the app's engines (context.py sets them)


def urls(first: str) -> list[str]:
    """Every engine's address: ENGINE_URLS (./shelf writes one for each card), or the one in the settings."""
    more = [u.strip() for u in os.environ.get("ENGINE_URLS", "").split(",") if u.strip()]
    return more if len(more) > 1 else [first]
