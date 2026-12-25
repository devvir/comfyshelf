"""Trying a job again, with a better chance than it had. A job that failed for want of memory failed in a situation:
what its engine still held, what ran beside it, what another program took of the card. Run again in the same
situation it fails again, so each new try changes one thing (a measure), and no measure is tried twice. With none
left, the job has failed, and its error says what was tried. Its user can always queue it again (failed.py), which
starts over.

What was tried is kept on the job (queue.care: the measures, in order), so it survives a restart."""
from __future__ import annotations

GB = 2 ** 30
TAKEN = 2 * GB  # of a card's memory taken by other programs: from here on it may be why a job failed (a desktop takes less)

OTHER = "other"    # on the card with more room
CLEAR = "clear"    # once the card is free of other programs' work: it waits until then
EMPTY = "empty"    # after its engine let go of everything it held
ALONE = "alone"    # with no other card at work: the machine's memory was short, not the card's
AGAIN = "again"    # as it was: the card or its driver failed, which often passes
ANYWAY = "anyway"  # its user sent it without waiting for the card to be free (in CLEAR's place)

SAID = {OTHER: "on the card with more free memory", CLEAR: "once the card was free of other programs", EMPTY: "after emptying the engine's memory",
        ALONE: "with no other job running", AGAIN: "as it was", ANYWAY: "without waiting for the card to be free"}


# as the Queue labels a job that runs with a measure
LABELS = {OTHER: "Out of memory on another card", CLEAR: "Card free again", EMPTY: "Out of memory before", ALONE: "Runs on its own", AGAIN: "Failed before", ANYWAY: "Sent anyway"}


def label(kept: str | None) -> str | None:
    m = of(kept)
    return LABELS[m[-1]] if m else None


def of(kept: str | None) -> tuple[str, ...]:
    """The measures a job was given so far, in order (queue.care)."""
    return tuple(x for x in (kept or "").split(",") if x in SAID)


def plus(kept: str | None, measure: str) -> str:
    return ",".join((*of(kept), measure))


def for_card(kept: str | None, *, better: bool, taken: int, hopeless: bool) -> str | None:
    """The next measure for a job that ran out of its card's memory; None when nothing would better its chances.
    better: another card has more room; taken: what other programs take of the card; hopeless: the job before it, of the
    same models, failed the same way with everything tried."""
    tried = of(kept)
    if better and OTHER not in tried:
        return OTHER
    if taken >= TAKEN and CLEAR not in tried and ANYWAY not in tried:
        return CLEAR
    if EMPTY not in tried and not hopeless:
        return EMPTY
    return None


def told(kept: str | None) -> str | None:
    """What a job that failed for good was tried with, as a sentence under its error."""
    said = [SAID[m] for m in dict.fromkeys(of(kept))]
    if not said:
        return None
    return f"ComfyShelf also ran this job {', '.join(said[:-1]) + ' and ' + said[-1] if len(said) > 1 else said[0]}."


def waits_text(card: str, taken: int) -> str:
    return f"Another program uses {taken / GB:.0f} GB of the memory of {card}. Close that program to run this job."


ALONE_TEXT = "This job runs with no other job beside it. It starts when the running jobs end."
