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
RETRIED = "Out of memory on another card"
MEMORY = "Needs less memory"  # the job ahead waits for the machine's memory
EVERY = "Alone in the queue"  # given every card (speed.py)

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


def _fits(j: Job, card: Card) -> bool:
    return j.need is None or card.room is None or j.need <= card.room


RAM_OWN = 4 * 2 ** 30  # of the memory an engine's process holds, what is its own and stays whatever it loads


def short_of_memory(j: Job, engine: str, holds: frozenset[str], ram_free: int, sizes: dict[str, int], ram_held: int | None) -> bool:
    """Rule 3: has the machine's memory no room for this job's models on this engine, while another engine works?
    ram_held known: the engine's process lets go of the models it holds for the job's, so the job's models (all of
    them) have what is free and what the process holds. Not known: only the models it does not hold are counted,
    against what is free. A job root pinned to this engine is never held back: root said where it runs."""
    if j.pin == engine:
        return False
    if ram_held is not None:
        return sum(sizes.get(m, 0) for m in j.models) > ram_free + max(0, ram_held - RAM_OWN)
    return sum(sizes.get(m, 0) for m in j.models - holds) > ram_free


def pick(waiting: list[Job], engine: str, holds: frozenset[str] = frozenset(), others: dict[str, frozenset[str] | Card] | None = None,
         policy: Policy = Policy(), room: int | None = None, ram_free: int | None = None, sizes: dict[str, int] | None = None,
         ram_held: int | None = None) -> Picked | None:
    """The job this engine takes, from the line's first `window` jobs. holds: the models it has loaded; room: the
    bytes a job can have on its card; others: each other engine's card (or just what it has loaded). In order:

    1. Only jobs this engine may take: not held for another engine, not pinned to another.
    2. Not a job too big for this card that fits another engine's card (policy.fit; off: in order). A job that fits no card runs on whichever
       card is free (ComfyUI makes do with the machine's memory: slower, but it runs).
    3. While another engine is at work: not a job whose models the machine's memory has no room for
       (short_of_memory; ram_held: the memory this engine's own process holds). Each engine keeps its own copy of a
       model in the machine's memory. Never a job pinned to this engine.
    4. A job passed over max_skips times is taken, the first such.
    5. With models loaded: the first job that loads only what it holds.
    6. With nothing loaded: the first job whose models no other engine holds (that engine will want it).
    7. Otherwise the first in line.
    A job held back by rule 3 is passed over like any other, and waited for once passed over max_skips times.
    sizes: each model file's bytes (for rule 3)."""
    cards = {k: v if isinstance(v, Card) else Card(holds=v) for k, v in (others or {}).items()}
    here = Card(holds=holds, room=room)
    may = [j for j in waiting[:policy.window] if j.engine in (None, engine) and j.pin in (None, engine)]
    mine = [j for j in may if not policy.fit or _fits(j, here) or j.pin == engine or not any(_fits(j, c) for c in cards.values())]
    short: list[Job] = []  # held back by rule 3
    if ram_free is not None and any(c.busy for c in cards.values()):
        short = [j for j in mine if short_of_memory(j, engine, holds, ram_free, sizes or {}, ram_held)]
        mine = [j for j in mine if j not in short]
        # Smaller jobs behind are taken meanwhile, but not for ever: each time, the job held back is passed over
        # once more. Passed over max_skips times, it is waited for: this engine takes nothing, so do the others, and
        # with no engine at work rule 3 no longer holds it back. Not while another engine runs a job as large (its
        # models at least half as big): that wait would be long, and the memory is truly taken.
        size = lambda models: sum((sizes or {}).get(m, 0) for m in models)  # noqa: E731
        due = next((j for j in short if j.skips >= policy.max_skips), None)
        if due and not any(c.busy and 2 * size(c.holds) >= size(due.models) for c in cards.values()):
            return None
    if not mine:
        return None
    first = mine[0]
    left = policy.fit and first is not may[0] and not _fits(may[0], here)  # the line's first was left for a card it fits

    def took(j: Job, why: str) -> Picked:
        at = may.index(j)
        ahead = tuple(x.id for x in may[:at] if x in mine or x in short)
        waits = any(x in short for x in may[:at])
        return Picked(j, why if (ahead and not waits) or why == PINNED else MEMORY if waits else FITS if left else "", ahead)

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
