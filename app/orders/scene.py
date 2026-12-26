"""The scenes of a film (app/films.py): a source is a scene's id. Each is a job of the film's template, made from the
pictures the scene names."""
from __future__ import annotations

import json

from fastapi import HTTPException

from .. import comfy, films, sending
from ..choosing import GenError
from . import Outcome


def each(request: dict) -> int:
    return 1


def work(c, sources: list[int], request: dict) -> Outcome:
    from ..routes import applying  # (the routes use the orders)
    film = c.execute("SELECT * FROM films WHERE id = ?", (request["film"],)).fetchone()
    if film is None:
        raise GenError("That film no longer exists.")
    jobs, wrong = [], {}
    for sid in sources:
        s = c.execute("SELECT * FROM film_scenes WHERE id = ? AND film = ?", (sid, film["id"])).fetchone()
        if s is None or s["job"]:  # taken out of the script meanwhile, or queued already
            continue
        text, pictures = films.words(film, s["prompt"])
        body = applying.ApplyIn(path=film["path"], image_ids=pictures, values={**json.loads(film["settings"]), "Prompt": text, "Seconds": s["seconds"]},
                                seeds=applying.Seeds(mode="list", spec=str(s["seed"])))
        try:
            made, _, why = applying.jobs_of(c, body, groups=[pictures])
        except HTTPException as e:
            if e.status_code == 503:
                raise comfy.ComfyError(str(e.detail)) from None
            made, why = [], {str(e.detail): 1}
        if not made:
            reason = next(iter(why), "The scene could not be queued.")
            c.execute("UPDATE film_scenes SET error = ? WHERE id = ?", (reason, sid))
            wrong[reason] = wrong.get(reason, 0) + 1
            continue
        job = made[0]
        job.task = f"Scene {s['n']}{' · ' + film['title'] if film['title'] else ''}"
        job.also = lambda pid, sid=sid: c.execute("UPDATE film_scenes SET job = ?, error = NULL WHERE id = ?", (pid, sid))
        jobs.append(job)
    c.commit()
    ids, _ = sending.queue(c, jobs)
    films.changed(film)
    return Outcome(len(ids), 0, sum(wrong.values()), wrong)
