"""What a job will ask of this machine, said in the queueing window before it is queued: that it needs more memory
than a card or the machine has, or that no other job will run beside it. Worked out as the queue does when it hands
jobs out (jobqueue.needs_of), from what the engines last said of their cards: nothing here waits on one."""
from __future__ import annotations

from pathlib import Path

from . import costs, dispatch, engines, jobqueue

GB = 2 ** 30


def _gb(n: int) -> str:
    return f"{n / GB:.0f} GB"


def said(card: int | None, ram: int | None, cards: list[int], machine: int | None, margin: int = 0, what: str = "This job") -> str | None:
    """The sentence for a job that takes this much of a card's memory and of the machine's; None when there is
    nothing to say. cards: each card's memory; machine: the machine's."""
    if card and cards and card > max(cards):
        return f"{what} needs about {_gb(card)} of card memory, and the largest card has {_gb(max(cards))}. It may run slowly or fail."
    if ram and machine and ram > machine - margin:
        return f"{what} needs about {_gb(ram)} of RAM, and the machine has {_gb(machine)}. It may run slowly or fail."
    if ram and machine and len(cards) > 1 and 2 * ram > machine - margin:
        return f"{what} needs about {_gb(ram)} of RAM, and the machine has {_gb(machine)}. There is room for one such job at a time, so two cards do not run it together."
    return None


def here() -> tuple[list[int], int | None, int]:
    """(each card's memory, the machine's, the part of it never counted on), as last known: nothing is waited for."""
    all_ = engines.machine or []
    for i, e in enumerate(all_):
        if e.total is None:
            engines.look_later(e, i)  # known the next time it is asked for
    mem = jobqueue._memory(policy_margin=jobqueue._margin())
    return [e.total for e in all_ if e.total], mem.total if mem else None, mem.margin if mem else 0


def of(c, graph: dict, models_dir, have=()) -> dict | None:
    """What to say of this workflow on this machine, and what would make it lighter: {text, use: {a model file it
    loads: the version of the same model here that takes less}, short: it may fail, and does not only run alone}. have: the engine's main models."""
    models = dispatch.models_of(graph)
    if not models or not engines.machine:
        return None
    cards, machine, margin = here()
    card, ram = jobqueue.needs_of(c, models, graph, models_dir)
    text = said(card, ram, cards, machine, margin)
    if not text:
        return None
    files = {m: f for m in models if (f := jobqueue._file(models_dir, m)) is not None}
    by_card = bool(card and cards and card > max(cards))  # what is short: a card's memory, else the machine's
    cost = costs.card if by_card else costs.ram_of
    use = {}
    for m in files:
        others = {x: f for x in costs.versions(m, have) if (f := jobqueue._file(models_dir, x)) is not None}
        best = min(others, key=lambda x: (cost(others[x]), -others[x].stat().st_size), default=None)
        if best and cost(files[m]) - cost(others[best]) >= GB:
            use[m] = best
    if files:
        most = max(files, key=lambda m: cost(files[m]))
        if (n := cost(files[most])) >= GB:
            text += f" The file {Path(most).name} takes {_gb(n)}" + ("." if by_card or costs.is_text(files[most]) else ", because files in its format are copied into RAM.")
        if most in use:
            text += f" {Path(use[most]).name} takes {_gb(n - cost(jobqueue._file(models_dir, use[most])))} less."
    return {"text": text, "use": use, "short": bool(by_card or ram and machine and ram > machine - margin)}


def of_file(size: int, own: int) -> tuple[str, bool]:
    """What a model file costs on this machine, as a sentence or two, and whether that is more than it has. size: the
    file's; own: what an engine copies of it into the machine's memory (costs.py)."""
    cards, machine, margin = here()
    card, ram = size + costs.ROOM, own + costs.BESIDE
    copied = f"{_gb(own)} of RAM is used for each card that runs it." if own else "It is read from the disk as needed, and takes no RAM of its own."
    text = f"This model takes about {_gb(card)} of card memory. {copied}"
    short = bool(cards and card > max(cards)) or bool(machine and ram > machine - margin)
    return f"{said(card, ram, cards, machine, margin, 'This model')} {copied}" if short else text, short
