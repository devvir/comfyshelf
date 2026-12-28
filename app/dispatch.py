"""Which waiting job a free engine takes next (notes/multi-gpu.md, section 3 and its review). One function without
side effects, so every rule can be tested without an engine.

The aim is the most work done, not the line's order kept: a job further down is taken ahead of others when that saves
loading a model. What was taken early, and why, is the caller's to show (the Queue says it), so nobody wonders."""
from __future__ import annotations

from dataclasses import dataclass

# why a job was taken ahead of others: short labels, shown in the Queue (CLAUDE.md: a label, not a sentence)
SAME_MODEL = "Same model"
FRESH_MODEL = "Model on no other card"
WAITED = "Waited long"
PINNED = "Run on this card"
FITS = "Fits this card"
MEMORY = "Needs less memory"  # the job ahead waits for the machine's memory
EVERY = "Alone in the queue"  # given every card (speed.py)
URGENT = "Someone is waiting"  # the prompt helper's text, asked for in the middle of a task

# the inputs of loader nodes that name a model file. LoRAs are left out: small, and quick to change
MODEL_INPUTS = ("ckpt_name", "unet_name", "vae_name", "clip_name", "clip_name1", "clip_name2", "clip_name3", "clip_name4")


def models_of(graph: dict) -> frozenset[str]:
    """The model files a job loads: what its engine holds in the card's memory once it has run."""
    out = set()
    for n in graph.values():
        ins = n.get("inputs") if isinstance(n, dict) else None
        if isinstance(ins, dict):
            out.update(str(ins[k]) for k in MODEL_INPUTS if isinstance(ins.get(k), str) and ins[k])
    return frozenset(out)


@dataclass(frozen=True)
class Job:
    id: str
    engine: str | None = None          # the engine it was (perhaps) already sent to: only that one takes it
    models: frozenset[str] = frozenset()
    pin: str | None = None             # the engine root said it runs on ("Run on"): no other takes it
    skips: int = 0                     # how often a job behind it was taken first
    need: int | None = None            # bytes of a card's memory it takes (learned, else its files' sizes); None: not known
    ram: int | None = None             # bytes of the machine's memory an engine's process holds while running it: measured, else worked out from its files (ram.py); None: not known
    tried: bool = False                # it ran before and its engine was stopped under it, or it failed for lack of memory: this time it is given all it was seen to take
    alone: bool = False                # it runs with no other card at work (care.ALONE)
    urgent: bool = False               # someone waits for it in the middle of what they are doing (the prompt helper's text): the next free card takes it first


@dataclass(frozen=True)
class Policy:
    window: int = 20      # how far down the line a job may be taken from
    affinity: bool = True  # prefer a job whose models the engine holds
    max_skips: int = 10   # passed over this often, a job is taken next whatever it loads
    fit: bool = True       # a job too big for this card's free memory waits for a card it fits (rule 2)


@dataclass(frozen=True)
class Picked:
    job: Job
    why: str = ""                    # "": it was its turn
    passed: tuple[str, ...] = ()     # the jobs ahead of it that this engine could have taken instead


@dataclass(frozen=True)
class Card:
    """An engine's card as it is now. room: the bytes a job can have there (what is free, plus what the engine itself
    holds and can let go); None: not known."""
    holds: frozenset[str] = frozenset()
    room: int | None = None
    busy: bool = False
    usable: bool = True  # it takes jobs like this one: not stopped by root, set aside, silent, or kept for other work
    ram_now: int | None = None  # bytes of the machine's memory its engine's process holds now (its own; None: it does not say)
    alone: bool = False  # the job it runs has the machine to itself (Job.alone): no other card is handed one
    ram_job: int | None = None  # what the job it runs, or is being handed, takes of the machine's memory (Job.ram); None: not known, or idle


def _fits(j: Job, card: Card) -> bool:
    return j.need is None or card.room is None or j.need <= card.room


def _will_fit(j: Job, card: Card) -> bool:
    """Is this other card one the job can be left for: known to have the room, and taking jobs? A card whose room
    is not known, or that takes no such job now, is not waited for: nothing says the job would ever run there."""
    return card.usable and card.room is not None and (j.need is None or j.need <= card.room)


@dataclass(frozen=True)
class Memory:
    """The machine's memory as it is now, in bytes. margin: what is never counted on (a share of the total)."""
    free: int      # what can still be taken (MemAvailable)
    total: int
    margin: int = 0
    first: float = 1.0  # the share of what a job was seen to take that must be free for its first try (a setting): the figure is a peak, held for a moment


def _left(mem: Memory, cards: dict[str, Card]) -> int:
    """What a new job can have: what is free, less the margin, less what the jobs other engines run or were just
    handed will still take (a job handed over a second ago has loaded nothing yet: free memory does not show it)."""
    return mem.free - mem.margin - sum(max(0, (c.ram_job or 0) - (c.ram_now or 0)) for c in cards.values() if c.busy)


def fits_now(j: Job, engine: str, mem: Memory | None, cards: dict[str, Card], ram_held: int | None) -> bool:
    """Has the machine's memory room for this job on this engine, beside what the other engines run? The job takes
    the place of what the engine's process holds now (ram_held). Not known (no figure for the job, an engine that
    does not say): it runs. So does a job root pinned to this engine, and any job while no other engine is at work:
    alone on the machine is the most room there is."""
    if mem is None or j.ram is None or ram_held is None or j.pin == engine or not any(c.busy for c in cards.values()):
        return True
    need = j.ram - ram_held
    return (need if j.tried else need * mem.first) <= _left(mem, cards)


def fits_beside(j: Job, head: Job, mem: Memory, cards: dict[str, Card], ram_held: int | None) -> bool:
    """Would the machine still have room for the line's first job (head) with this one running? Counted: both jobs,
    and what is taken by everything that is not an engine (ComfyShelf's server, other programs)."""
    engines_hold = (ram_held or 0) + sum(c.ram_now or 0 for c in cards.values())
    else_held = max(0, mem.total - mem.free - engines_hold)
    return (j.ram or 0) + (head.ram or 0) + else_held <= mem.total - mem.margin


AT_REST = 3 * 2 ** 30  # what an engine's process holds with nothing loaded: all it can be brought down to (ram.IDLE)


def let_go(j: Job, ram_held: int | None, mem: Memory, cards: dict[str, Card], idle: dict[str, int]) -> list[str]:
    """The engines at rest to empty so the machine has room for this job: those holding the most first, and no more of
    them than it takes. idle: each engine at rest, with what its process holds. None of them when there is room
    already, when nothing is known of the job, or when emptying them all would not be enough (their models would be
    read again for nothing)."""
    if j.ram is None or ram_held is None:
        return []
    short, out = j.ram - ram_held - _left(mem, cards), []
    for i, held in sorted(idle.items(), key=lambda x: -x[1]):
        if short <= 0:
            break
        if held > AT_REST:
            out.append(i)
            short -= held - AT_REST
    return out if short <= 0 else []


def waits_for_memory(waiting: list[Job], engine: str, others: dict[str, Card], policy: Policy, room: int | None,
                     mem: Memory | None, ram_held: int | None) -> tuple[Job, int, int] | None:
    """When pick took nothing: (the job the engine waits for, the bytes it needs more than the engine holds, the
    bytes there are) if the machine's memory is why; None otherwise. What the queue says on that job."""
    if mem is None:
        return None
    mine = _mine(waiting, engine, others, policy, room)
    if not mine or fits_now(mine[0], engine, mem, others, ram_held):
        return None
    return mine[0], (mine[0].ram or 0) - (ram_held or 0), max(0, _left(mem, others))


def _mine(waiting: list[Job], engine: str, cards: dict[str, Card], policy: Policy, room: int | None) -> list[Job]:
    """Rules 1 and 2: the jobs this engine may take and does not leave for another card."""
    here = Card(room=room)
    may = [j for j in waiting[:policy.window] if j.engine in (None, engine) and j.pin in (None, engine)]
    return [j for j in may if not policy.fit or _fits(j, here) or j.pin == engine or j.skips >= policy.max_skips
            or not any(_will_fit(j, c) for c in cards.values())]


def pick(waiting: list[Job], engine: str, holds: frozenset[str] = frozenset(), others: dict[str, frozenset[str] | Card] | None = None,
         policy: Policy = Policy(), room: int | None = None, mem: Memory | None = None, ram_held: int | None = None) -> Picked | None:
    """The job this engine takes, from the line's first `window` jobs. holds: the models it has loaded; room: the
    bytes a job can have on its card; others: each other engine's card (or just what it has loaded); mem: the
    machine's memory; ram_held: what this engine's own process holds of it. In order:

    1. Only jobs this engine may take: not held for another engine, not pinned to another.
    2. Not a job too big for this card that another engine's card is known to have room for and would take
       (policy.fit; off: in order), until the job was passed over max_skips times. A job that fits no such card runs
       on whichever card is free (ComfyUI makes do with the machine's memory: slower, but it runs).
       A job that must run alone (Job.alone) is waited for once it is first: no card starts another before it, nor
       beside it while it runs.
    3. The machine's memory (fits_now). The first job left is the line's: if there is room for it now, only jobs
       there is room for are taken. If there is not, the line's first job is waited for: a job behind it is taken
       only if there is room for it now and there would still be room for the first one beside it (fits_beside).
       With no such job, nothing is taken, and the first job says what it waits for (waits_for_memory).
    4. A job passed over max_skips times is taken, the first such.
    5. With models loaded: the first job that loads only what it holds.
    6. With nothing loaded: the first job whose models no other engine holds (that engine will want it).
    7. Otherwise the first in line."""
    cards = {k: v if isinstance(v, Card) else Card(holds=v) for k, v in (others or {}).items()}
    here = Card(holds=holds, room=room)
    may = [j for j in waiting[:policy.window] if j.engine in (None, engine) and j.pin in (None, engine)]
    mine = _mine(waiting, engine, cards, policy, room)
    if not mine:
        return None
    hurry = next((j for j in mine if j.urgent), None)
    if hurry is None:  # a job that has the machine to itself: nothing starts beside it, and once it is first nothing starts before it
        others_work = any(c.busy for c in cards.values())
        if any(c.busy and c.alone for c in cards.values()) or (mine[0].alone and others_work):
            return None
        if may[0].alone and may[0] not in mine:  # first, and left for another card it fits: this one starts nothing before it
            return None
        if mine[0].alone:
            return Picked(mine[0], "", tuple(x.id for x in may[:may.index(mine[0])]))
        mine = [j for j in mine if not j.alone]  # further down the line: its turn comes
    head = mine[0]
    waits = not fits_now(head, engine, mem, cards, ram_held)  # the line's first job has no room yet: it is waited for
    if waits:
        mine = [j for j in mine[1:] if fits_now(j, engine, mem, cards, ram_held) and fits_beside(j, head, mem, cards, ram_held)]
    else:
        mine = [j for j in mine if fits_now(j, engine, mem, cards, ram_held)]
    if not mine:
        return None
    first = mine[0]
    hurry = next((j for j in mine if j.urgent), None)
    if hurry is not None:  # 0. a job someone waits for, whatever the card holds and whoever was passed over
        return Picked(hurry, URGENT if hurry is not may[0] else "", tuple(x.id for x in may[:may.index(hurry)]))
    left = policy.fit and first is not may[0] and not _fits(may[0], here)  # the line's first was left for a card it fits

    def took(j: Job, why: str) -> Picked:
        at = may.index(j)
        ahead = tuple(x.id for x in may[:at])  # every job ahead that this engine may take, whatever rule kept it back: each is passed over
        chose = any(x in mine for x in may[:at])  # it was taken ahead of a job this engine could have run now: why says which preference
        return Picked(j, why if (chose and not waits) or why == PINNED else MEMORY if waits else FITS if left else "", ahead)

    if first.pin == engine:
        return took(first, PINNED)
    late = next((j for j in mine if j.skips >= policy.max_skips), None)
    if late:
        return took(late, WAITED)
    if not policy.affinity:
        return took(first, "")
    if holds:
        same = next((j for j in mine if j.models and j.models <= holds), None)
        if same:
            return took(same, SAME_MODEL)
        return took(first, "")
    taken = [c.holds for c in cards.values() if c.holds]
    fresh = next((j for j in mine if not any(j.models and j.models <= m for m in taken)), None)
    return took(fresh or first, FRESH_MODEL if fresh else "")
