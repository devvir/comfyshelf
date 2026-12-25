"""What a job will ask of this machine, said in the queueing window before it is queued: that it needs more memory
than a card or the machine has, or that no other job will run beside it. Worked out as the queue does when it hands
jobs out (jobqueue.needs_of), from what the engines last said of their cards: nothing here waits on one."""
from __future__ import annotations

from . import dispatch, engines, jobqueue

GB = 2 ** 30


def _gb(n: int) -> str:
    return f"{n / GB:.0f} GB"


def said(card: int | None, ram: int | None, cards: list[int], machine: int | None, margin: int = 0) -> str | None:
    """The sentence for a job that takes this much of a card's memory and of the machine's; None when there is
    nothing to say. cards: each card's memory; machine: the machine's."""
    if card and cards and card > max(cards):
        return f"This job needs about {_gb(card)} of card memory, and the largest card has {_gb(max(cards))}. It may run slowly or fail."
    if ram and machine and ram > machine - margin:
        return f"This job needs about {_gb(ram)} of memory, and the machine has {_gb(machine)}. It may run slowly or fail."
    if ram and machine and len(cards) > 1 and 2 * ram > machine - margin:
        return f"This job needs about {_gb(ram)} of the machine's {_gb(machine)} of memory. Only one such job runs at a time."
    return None


def of(c, graph: dict, models_dir) -> str | None:
    """What to say of this workflow on this machine."""
    all_ = engines.machine
    models = dispatch.models_of(graph)
    if not models or not all_:
        return None
    for i, e in enumerate(all_):
        if e.total is None:
            engines.look_later(e, i)  # known the next time the plan is asked for
    mem = jobqueue._memory(policy_margin=jobqueue._margin())
    return said(*jobqueue.needs_of(c, models, graph, models_dir), [e.total for e in all_ if e.total],
                mem.total if mem else None, mem.margin if mem else 0)
