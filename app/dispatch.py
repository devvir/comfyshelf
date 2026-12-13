"""Which waiting job a free engine takes next (docs/multi-gpu.md, section 3 and its review). One function without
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


@dataclass(frozen=True)
class Policy:
    window: int = 20      # how far down the line a job may be taken from
    affinity: bool = True  # prefer a job whose models the engine holds
    max_skips: int = 10   # passed over this often, a job is taken next whatever it loads


@dataclass(frozen=True)
class Picked:
    job: Job
    why: str = ""                    # "": it was its turn
    passed: tuple[str, ...] = ()     # the jobs ahead of it that this engine could have taken instead


def pick(waiting: list[Job], engine: str, holds: frozenset[str] = frozenset(), others: dict[str, frozenset[str]] | None = None,
         policy: Policy = Policy()) -> Picked | None:
    """The job this engine takes, from the line's first `window` jobs. holds: the models it has loaded; others: what
    each other engine has loaded. In order:

    1. Only jobs this engine may take: not held for another engine, not pinned to another.
    2. A job passed over max_skips times is taken, the first such.
    3. With models loaded: the first job that loads exactly what it holds.
    4. With nothing loaded: the first job whose models no other engine holds (that engine will want it).
    5. Otherwise the first in line."""
    mine = [j for j in waiting[:policy.window] if j.engine in (None, engine) and j.pin in (None, engine)]
    if not mine:
        return None
    first = mine[0]

    def took(j: Job, why: str) -> Picked:
        ahead = tuple(x.id for x in mine[:mine.index(j)])
        return Picked(j, why if ahead or why == PINNED else "", ahead)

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
    taken = [m for m in (others or {}).values() if m]
    fresh = next((j for j in mine if not any(j.models and j.models <= m for m in taken)), None)
    return took(fresh or first, FRESH_MODEL if fresh else "")
