"""New task: Generate again, Convert to video, and a task from nothing. A source is an image's id or a job's (text), of
a batch, where each keeps what the form does not set for all; or the one thing a form was opened on ({image_id, task_id,
blank}), which is worked out just as its window shows it."""
from __future__ import annotations

from .. import context, generate, users
from . import Outcome


def each(request: dict) -> int:
    if request.get("seed_mode") == "same":
        return 1
    if request.get("seed_mode") == "list":
        return max(1, len(generate.parse_seed_spec(request.get("seed_spec") or "")))
    return max(1, int(request.get("count") or 1))


def worked(c, sources: list, request: dict) -> dict:
    """The jobs these sources make (generate.work_out). Nothing here waits on an engine: what it said before is what
    the jobs are checked against (comfy.Client.known). Only its model lists, never given yet, are asked for now."""
    one = sources[0] if sources and isinstance(sources[0], dict) else {}
    req = {**request, **one, "image_ids": [s for s in sources if isinstance(s, int)], "task_ids": users.own_jobs(c, [s for s in sources if isinstance(s, str)])}
    return generate.work_out(c, req, lambda: source(c, one.get("image_id"), None, one.get("task_id"), one.get("blank")),
                             context.comfy_client.known(generate.LISTS), context.shelf)


def source(c, image=None, prompt=None, task=None, blank=False):
    """The row a form is opened on."""
    if task:
        if not users.sees_job(c, task):  # another space's job: as if not there
            raise generate.GenError("That job is no longer in the queue.")
        return generate.task_row(c, task)
    if blank and image is None and not prompt:
        return generate.blank_row(context.comfy_client)
    return generate.template_row(c, image, prompt, any_file=True)


def work(c, sources: list, request: dict) -> Outcome:
    r = generate.queue(c, worked(c, sources, request), request)
    return Outcome(r["sent"], r["skipped"], r["failed"], r["why"])
