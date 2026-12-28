"""Jobs put in the queue: the one place that does it for work done on the library's files (New task, Convert to video,
Enhance, the templates, Inspect, automatic enhancement). What makes a job says what the job is (Job). Everything
after that is here, once: the write, the batch, its place at the top or the end, what was submitted, the values its
images get, and leaving out a job that is made or queued already."""
from __future__ import annotations

import threading
import time
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field

from . import jobqueue, jobvalues, users
from .states import IMG, sql_in

DONE_GRACE = 30 * 60  # a job done this recently may not have its image read yet


@dataclass
class Job:
    graph: dict                      # what the engine runs
    sig: str                         # what it makes (workflow.signature): the same job, the same image
    kind: str                        # what sent it: task | enhance | auto | extend | apply | inspect (submissions.kind)
    source: int | None               # the image it is made from
    task: str                        # what it does, as the Queue names it
    seed: int | None = None
    what: str | None = None          # what is done to its source (submissions.what)
    artifact: int | None = None      # the source's artifact it starts from instead
    keep: bool = False               # its source stays in the gallery
    inputs: list[tuple[str, str]] | None = None  # the files it needs, (path here, name on the engine)
    lane: str | None = None          # the side engines' (side.py)
    workflow: dict | None = None     # the canvas its result carries
    extra: dict | None = None        # the rest of what the result carries (made.py)
    values: dict | Callable[[], dict] = field(default_factory=dict)  # what its images get; a function is asked just before it is queued
    prompt_less: bool = False        # its workflow has no prompt: the values are the job's own
    twice: bool = False              # queued though the same job is made or queued already
    also: Callable[[str], None] | None = None  # writes that belong with it, given its id
    card: bool = True                # the gallery shows what it is making while it waits and runs (False: a piece of a long video, segments.py)
    more: list[tuple[str, int]] = field(default_factory=list)  # other files in the same job: (sig, image), each a submission of its own


def taken(c, sigs: list[str]) -> dict[str, str]:
    """Where jobs with these signatures are already, in this space: "kept" (an image in the library), "queued" (a job
    queued, or done less than DONE_GRACE ago: its image may not be read yet) or "trashed" (an image in the trash).
    A new job is not in it. One look for every 500, however many sources they come from."""
    out: dict[str, str] = {}
    P, sigs = users.profile_id(), list(dict.fromkeys(sigs))
    for i in range(0, len(sigs), 500):
        chunk = sigs[i:i + 500]
        q = ",".join("?" * len(chunk))
        queued = {r[0] for r in c.execute(f"""SELECT s.gen_sig FROM submissions s JOIN queue j ON j.id = s.prompt_id
                   WHERE j.profile = ? AND s.gen_sig IN ({q})
                   AND (s.status='queued' OR (s.status='done' AND s.created > ?))""", [P, *chunk, time.time() - DONE_GRACE])}
        # (by signature, not by space: the space's own index would read every image it has)
        made = {}
        for sig, missing in c.execute(f"SELECT gen_sig, missing FROM images INDEXED BY ix_images_sig WHERE missing IN {sql_in((IMG.PRESENT, IMG.TRASHED))} "
                                      f"AND profile=? AND gen_sig IN ({q})", [P, *chunk]):
            made[sig] = "kept" if missing == IMG.PRESENT or made.get(sig) == "kept" else "trashed"
        for sig in chunk:
            where = "kept" if made.get(sig) == "kept" else "queued" if sig in queued else made.get(sig)
            if where:
                out[sig] = where
    return out


_one = threading.Lock()  # one piece of work at a time puts its jobs in the queue: the next one sees them all, and leaves out those it has too


def queue(c, jobs: list[Job], front: bool = False, batch: str | None = None) -> tuple[dict[int, str], Counter]:
    """These jobs in the queue, in their order: at its end, or at its top. ({place in jobs: its id}, how many were
    left out by where they are already: kept, trashed, queued). batch: what automatic enhancement ranks them within."""
    ids: dict[int, str] = {}
    profile = users.profile_id()
    place, step = jobqueue.room_at_top(c, len(jobs)) if front and jobs else (None, 0.0)
    with _one, jobqueue.batch(c) as breathe, jobqueue.laid(place, step):
        have = taken(c, [j.sig for j in jobs if not j.twice])
        late = Counter(have[j.sig] for j in jobs if not j.twice and j.sig in have)
        for n, j in enumerate(jobs):
            if not j.twice and j.sig in have:
                continue
            values = j.values() if callable(j.values) else j.values

            def also(pid: str, j: Job = j) -> None:
                c.executemany("""INSERT INTO submissions(prompt_id, gen_sig, source_id, source_artifact, seed, created, kind, batch, profile, keep_source, what)
                                 VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
                              [(pid, sig, source, j.artifact, j.seed, time.time(), j.kind, batch, profile, int(j.keep), j.what) for sig, source in [(j.sig, j.source), *j.more]])
                if j.also:
                    j.also(pid)
            pid = jobqueue.add(c, j.graph, workflow=j.workflow, extra=j.extra, inputs=j.inputs, lane=j.lane, task=j.task, also=also, **({} if j.card else {"source": jobqueue.PIECE}))
            jobvalues.give(c, pid, profile, values, prompt_less=j.prompt_less)
            ids[n] = pid
            breathe()
    c.commit()
    if ids:
        jobqueue.queued(c)  # that is all queueing does. The queue's worker hands jobs to engines; one an engine refuses shows as failed in the Queue
    return ids, late
