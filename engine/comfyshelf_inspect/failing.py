"""A checker that fails says so as its answer, and the job goes on.

An Inspect job holds several checkers, and often several images. A checker that raised ended the whole job: what
the other checkers had found for that image, and everything about the job's other images, was lost with it (HADM
failing on its weights took Counts' and the vision model's answers along, for every image). A checker's own failure
is now what it answers ({"checker", "error"}), kept with the image as "could not look", and run again next time.

Two things still end the job, because they are the queue's to handle: being stopped, and running out of memory
(another card, or a later try). No imports from ComfyUI here: the tests run this as it is."""
from __future__ import annotations

import functools
import re

LONGEST = 200


def brief(e: BaseException) -> str:
    """An error in a sentence, for the person who started the job: its first line, without a terminal's colour
    codes, and no essay (a library's errors run to paragraphs)."""
    line = next((x.strip() for x in re.sub(r"\x1b\[[0-9;]*m", "", str(e)).splitlines() if x.strip()), type(e).__name__)
    return line if len(line) <= LONGEST else line[:LONGEST - 3].rstrip() + "..."


def its_own(out_of_memory=lambda e: False, say=print):
    """Wraps a checker node's function (ComfyUI calls it with its inputs by name, `checker` among them)."""
    def wrap(method):
        @functools.wraps(method)
        def run(self, *args, **kwargs):
            try:
                return method(self, *args, **kwargs)
            except Exception as e:  # noqa: BLE001 - (a job being stopped is not an Exception: it still stops)
                if out_of_memory(e):
                    raise
                out = {"checker": kwargs.get("checker") or "", "error": brief(e)}
                say(f"[ComfyShelf] the checker {out['checker'] or '?'} failed: {e}")  # the whole of it, in the engine's log
                return {"ui": {"inspection": [out]}, "result": (out,)}
        return run
    return wrap
