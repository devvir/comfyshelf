"""Movies kept, made and joined. The script is saved as it is written (save), and nothing is made until it is asked for
(make): the scenes that are new, or whose words, people or settings are not those their video was made from. Each is a
job of its own, so several cards make several at once, and each is seen as soon as it is there. When every scene has
its video they are joined (join), by a worker.

How a scene is doing is not stored: its job and its video say so (scenes)."""
from __future__ import annotations

import hashlib
import json
import logging
import random
import re
import time

from app.extension import Loop, Outcome, Refused, database, events, library, queue, spaces, templates, writing

from . import director, script

log = logging.getLogger("comfyshelf.movies")
KIND = "scene"      # the kind of work (ORDERS)
CHANGED = "x.movies.changed"
MOST = 100          # scenes of a movie
LANGUAGES = ("en", "story")


class Stale(Exception):
    """The movie changed elsewhere since it was read."""


# ---------------------------------------------------------------- the script
def row(id: int):
    """A movie of the space the request is in, or None."""
    return database().execute("SELECT * FROM x_movies WHERE id = ? AND space = ?", (id, spaces.current())).fetchone()


def script_of(m) -> dict:
    """A movie's row as script.py reads it."""
    return {"cast": json.loads(m["cast_"]), "look": m["look"], "music": bool(m["music"]), "language": m["language"], "longest": m["longest"]}


def new(title: str = "", pictures: list[int] = (), path: str = "") -> int:
    """A movie begun, with these pictures as its cast, to be named."""
    cast = [{"name": f"Person {k}", "also": [], "what": "person", "look": "", "voice": "", "picture": p} for k, p in enumerate(dict.fromkeys(pictures), 1)]
    c, now = database(), time.time()
    id = c.execute("INSERT INTO x_movies (space, user, title, cast_, path, created_at, changed_at) VALUES (?,?,?,?,?,?,?)",
                   (spaces.current(), spaces.user(), title.strip(), json.dumps(cast), path, now, now)).lastrowid
    c.commit()
    changed(id, spaces.current())
    return id


def _shots(shots: list[dict]) -> str:
    """As kept. fixed: its length was typed; else it is the language model's, or none (worked out: script.estimate)."""
    return json.dumps([{"text": s["text"].strip(), "seconds": max(script.SHORTEST, float(s["seconds"])) if s.get("seconds") else None,
                        "fixed": bool(s.get("fixed") and s.get("seconds"))} for s in shots], ensure_ascii=False)


def save(id: int, body: dict) -> None:
    """The script as it is written now. rev: the one it was read as. A scene keeps what it had been made of: whether its
    video is still right is worked out when asked (scenes)."""
    c, m = database(), row(id)
    if m is None:
        raise Refused("That movie no longer exists.")
    if body["rev"] != m["rev"]:
        raise Stale
    if len(body["scenes"]) > MOST:
        raise Refused(f"A movie has at most {MOST} scenes.")
    c.execute("""UPDATE x_movies SET title=?, story=?, look=?, cast_=?, language=?, path=?, settings=?, music=?, keep=?, longest=?, rev=rev+1, changed_at=? WHERE id=?""",
              (body["title"].strip(), body["story"], body["look"].strip(), json.dumps(body["cast"], ensure_ascii=False), body["language"] if body["language"] in LANGUAGES else "en",
               body["path"], json.dumps(body["settings"], sort_keys=True), int(body["music"]), int(body["keep"]), min(script.MOST, max(script.MIN, body["longest"])), time.time(), id))
    _put_scenes(c, id, body["scenes"])
    c.commit()
    changed(id, m["space"])


def _put_scenes(c, id: int, told: list[dict]) -> None:
    """These scenes, in this order: those it has (by id) changed, the others added, those left out gone, and their jobs
    with them."""
    had = {r["id"]: r for r in c.execute("SELECT id, job FROM x_movie_scenes WHERE movie = ?", (id,))}
    kept = set()
    for n, s in enumerate(told, 1):
        if s.get("id") in had and s["id"] not in kept:
            kept.add(s["id"])
            c.execute("UPDATE x_movie_scenes SET n = ?, place = ?, shots = ? WHERE id = ?", (n, s["place"].strip(), _shots(s["shots"]), s["id"]))
        else:
            kept.add(c.execute("INSERT INTO x_movie_scenes (movie, n, place, shots, seed) VALUES (?,?,?,?,?)",
                               (id, n, s["place"].strip(), _shots(s["shots"]), random.randrange(2**32))).lastrowid)
    gone = [r for i, r in had.items() if i not in kept]
    c.executemany("DELETE FROM x_movie_scenes WHERE id = ?", [(r["id"],) for r in gone])
    c.commit()
    now = queue.states([r["job"] for r in gone if r["job"]])
    queue.cancel([j for j, s in now.items() if s["state"] in ("waiting", "running")])


def delete(id: int) -> bool:
    """The script gone. Its videos stay in the gallery, and what is on its way goes on."""
    m = row(id)
    if m is None:
        return False
    c = database()
    c.execute("DELETE FROM x_movie_scenes WHERE movie = ?", (id,))
    c.execute("DELETE FROM x_movies WHERE id = ?", (id,))
    c.commit()
    changed(id, m["space"])
    return True


def changed(id: int, space: int) -> None:
    events.emit(CHANGED, space, id=id)


# ---------------------------------------------------------------- how it is doing
def mark_of(m, s: dict) -> str:
    """What a scene's video depends on, as a fingerprint: the same, the same video."""
    text, pictures = script.told(script_of(m), s)
    return hashlib.sha256(json.dumps([m["path"], json.loads(m["settings"]), [[p, box] if box else p for p, box in pictures], text, script.length(s, m["longest"]), s["seed"]], sort_keys=True).encode()).hexdigest()[:32]


def scenes(m) -> list[dict]:
    """A movie's scenes in order, each with its video and its state: adding (its job is still to be added to the queue),
    waiting, running, done, failed (error says why) or none. stale: the script has changed since its video, or its job,
    was made."""
    told = [{**dict(r), "shots": json.loads(r["shots"])} for r in database().execute("SELECT * FROM x_movie_scenes WHERE movie = ? ORDER BY n, id", (m["id"],))]
    jobs = [s["job"] for s in told if s["job"]]
    made, now, adding = library.made_by(jobs), queue.states(jobs), queue.asked(KIND, "movie", m["id"])
    for s in told:
        s["video"], j = made.get(s["job"]), now.get(s["job"])
        s["stale"] = bool(s["job"] and s["mark"] and s["mark"] != mark_of(m, s))
        if s["video"]:
            s["state"] = "done"
        elif s["error"]:
            s["state"] = "failed"
        elif not s["job"]:
            s["state"] = "adding" if adding else "none"
        elif j and j["state"] in ("waiting", "running", "failed"):
            s["state"], s["error"] = j["state"], j["error"]
        else:  # done a moment ago: its file is about to be read
            s["state"] = "running" if j and j["state"] == "done" and time.time() - (j["ended"] or 0) < 120 else "none"
    return told


def to_make(told: list[dict]) -> list[dict]:
    return [s for s in told if s["stale"] or s["state"] in ("none", "failed")]


# ---------------------------------------------------------------- made
def make(id: int, front: bool = False, again: list[int] = ()) -> dict:
    """The scenes that need a video, queued; those of `again` too, with another seed. Refused when one cannot be made."""
    c, m = database(), row(id)
    if m is None:
        raise Refused("That movie no longer exists.")
    told = scenes(m)
    if not told:
        raise Refused("Write a scene first.")
    most = templates.of_scenes(m["path"])
    here = library.files({x["picture"] for x in json.loads(m["cast_"]) if x.get("picture") is not None})
    of = script_of(m)
    wanted = [s for s in told if s in to_make(told) or s["id"] in again]
    for s in wanted:
        if why := script.problem(of, s, told.index(s) + 1, most):
            raise Refused(why)
        if any(p not in here for p, _ in script.told(of, s)[1]):
            raise Refused(f"A picture of somebody in scene {told.index(s) + 1} is no longer in the gallery.")
    for s in wanted:
        seed = random.randrange(2**32) if s["id"] in again else s["seed"]
        c.execute("UPDATE x_movie_scenes SET job = NULL, error = NULL, seed = ?, mark = ? WHERE id = ?", (seed, mark_of(m, {**s, "seed": seed}), s["id"]))
    c.execute("UPDATE x_movies SET error = NULL WHERE id = ?", (id,))
    c.commit()
    queue.cancel([s["job"] for s in wanted if s["job"] and s["state"] in ("waiting", "running")])
    out = queue.ask(KIND, [s["id"] for s in wanted], {"movie": id}, front)
    joiner.wake()  # (scenes only taken out or put in another order: joined from those there are)
    changed(id, m["space"])
    return out


class SceneWork:
    """The kind of work: a source is a scene's id, and each is one job (ORDERS)."""

    @staticmethod
    def each(request: dict) -> int:
        return 1

    @staticmethod
    def work(c, sources: list[int], request: dict) -> Outcome:
        m = c.execute("SELECT * FROM x_movies WHERE id = ?", (request.get("movie", request.get("film")),)).fetchone()  # (film: asked before films were movies)
        if m is None:
            raise Refused("That movie no longer exists.")
        jobs, wrong, of = [], {}, script_of(m)
        for sid in sources:
            r = c.execute("SELECT * FROM x_movie_scenes WHERE id = ? AND movie = ?", (sid, m["id"])).fetchone()
            if r is None or r["job"]:  # taken out of the script meanwhile, or queued already
                continue
            s = {**dict(r), "shots": json.loads(r["shots"])}
            text, pictures = script.told(of, s)

            def kept(pid, sid=sid, mark=mark_of(m, s)):
                c.execute("UPDATE x_movie_scenes SET job = ?, mark = ?, error = NULL WHERE id = ?", (pid, mark, sid))
            try:
                jobs.append(templates.job(m["path"], [p for p, _ in pictures], {**json.loads(m["settings"]), "Prompt": text, "Seconds": script.length(s, m["longest"])}, s["seed"],
                                          f"Scene {s['n']}{' · ' + m['title'] if m['title'] else ''}", also=kept, boxes=[b for _, b in pictures]))
            except Refused as e:
                why = str(e)
                c.execute("UPDATE x_movie_scenes SET error = ? WHERE id = ?", (why, sid))
                wrong[why] = wrong.get(why, 0) + 1
        c.commit()
        ids = queue.send(jobs)
        changed(m["id"], m["space"])
        return Outcome(len(ids), 0, sum(wrong.values()), wrong)


# ---------------------------------------------------------------- written by a language model
def direct(id: int, model: str | None = None, scene: int | None = None, wish: str = "") -> None:
    """The story written as scenes and shots by a language model, or one scene of it again, as wished. Its answer is
    read when it comes (written)."""
    c, m = database(), row(id)
    if m is None:
        raise Refused("That movie no longer exists.")
    if m["writing"]:
        raise Refused("This movie is being written already.")
    every = writing.models()
    with_ = next((x for x in every if x["here"] and (not model or x["file"] == model)), None) or next((x for x in every if x["here"]), None)
    if with_ is None:
        raise Refused(f"Writing scenes needs a language model, such as {every[0]['file']}.")
    of = script_of(m)
    if scene is None:
        if not m["story"].strip():
            raise Refused("Write the story first.")
        text = m["story"].strip()
        length = min(16000, 2500 + int(1.2 * len(text)))  # tokens: a script is several times its story, and room for more than it needs is memory taken
    else:
        s = next((s for s in scenes(m) if s["id"] == scene), None)
        if s is None:
            raise Refused("That scene no longer exists.")
        text, length = director.one_scene(s, wish or "Write this scene better: clearer shots, and cuts as a film has.", m["longest"]), 1500
    asked = writing.ask("movie", director.instructions(of, again=scene is not None), text, with_, length)
    c.execute("UPDATE x_movies SET writing = ?, writing_scene = ?, note = NULL WHERE id = ?", (asked["id"], scene, id))
    c.commit()
    changed(id, m["space"])


def stop_writing(id: int) -> None:
    c, m = database(), row(id)
    if m is None or not m["writing"]:
        return
    c.execute("UPDATE x_movies SET writing = NULL, writing_scene = NULL WHERE id = ?", (id,))
    c.commit()
    writing.stop(m["writing"], m["space"])
    changed(id, m["space"])


@events.on("prompt.rewritten")
def written(e) -> None:
    m = database().execute("SELECT * FROM x_movies WHERE writing = ?", (e.data["id"],)).fetchone()
    if m is not None:
        take_in(m)


def take_in(m) -> None:
    """A language model's answer, once it is there, is the script. One that is no script says so, and changes nothing."""
    c, got = database(), writing.answer(m["writing"], m["space"])
    if got and got["state"] == "waiting":
        return
    people, told = director.read((got or {}).get("result") or "", m["longest"])
    note = None
    if not told:
        note = (got or {}).get("error") or "The language model's answer was not a script. Try again."
    elif m["writing_scene"] is None:
        _put_scenes(c, m["id"], told)
        cast = json.loads(m["cast_"])
        c.execute("UPDATE x_movies SET cast_ = ? WHERE id = ?", (json.dumps(cast + director.added(cast, people), ensure_ascii=False), m["id"]))
    else:  # one scene, which may have become several
        have = [{"id": s["id"], "place": s["place"], "shots": s["shots"]} for s in scenes(m)]
        at = next((k for k, s in enumerate(have) if s["id"] == m["writing_scene"]), None)
        if at is not None:
            first, *more = told
            _put_scenes(c, m["id"], [*have[:at], {"id": have[at]["id"], "place": first["place"] or have[at]["place"], "shots": first["shots"]}, *more, *have[at + 1:]])
    c.execute("UPDATE x_movies SET writing = NULL, writing_scene = NULL, note = ?, rev = rev + 1, changed_at = ? WHERE id = ?", (note, time.time(), m["id"]))
    c.commit()
    changed(m["id"], m["space"])


# ---------------------------------------------------------------- joined
def _name(m) -> str:
    return re.sub(r"[^\w.-]+", " ", m["title"]).strip(" .")[:80] or f"Movie {m['id']}"


def text_of(m, told: list[dict]) -> str:
    """The whole script as one text: what the movie is described by in the gallery."""
    parts = [m["look"]] if m["look"] else []
    for k, s in enumerate(told, 1):
        parts.append("\n".join([f"[Scene {k}] {s['place']}".rstrip(), *(x["text"] for x in s["shots"])]))
    return "\n\n".join(parts)


def join(id: int) -> int | None:
    """The movie made from its scenes' videos, when each has one and they are not the ones it was last made from. The
    one before gives way to it (to the trash, unless it is to be kept). The new one's id."""
    c = database()
    m = c.execute("SELECT * FROM x_movies WHERE id = ?", (id,)).fetchone()
    told = scenes(m) if m else []
    if len(told) < 2 or any(s["state"] != "done" or s["stale"] for s in told):
        return None
    of = json.dumps([s["video"]["sha256"] for s in told])
    if m["joined"] == of:
        return None
    c.execute("UPDATE x_movies SET joined = ?, error = NULL WHERE id = ?", (of, id))  # said first: what fails is not tried again and again
    c.commit()
    changed(id, m["space"])
    made = None
    for more in (0.1, 0.5, 2, None):
        try:
            with spaces.being(m["user"], m["space"]):
                made = library.join([(s["video"]["id"], None, None) for s in told], name=_name(m), metadata=library.metadata(told[0]["video"]["path"], text_of(m, told)))
                before = library.files([m["video"]]).get(m["video"]) if m["video"] else None
                c.execute("UPDATE x_movies SET video = ? WHERE id = ?", (made, id))
                c.commit()
                if before and before["id"] != made and not m["keep"]:
                    library.trash(before)
            break
        except (ValueError, OSError, PermissionError) as e:
            c.rollback()
            now = scenes(m)
            if more and [s["video"] and s["video"]["path"] for s in now] != [s["video"]["path"] for s in told] and all(s["video"] for s in now):
                told = now  # a scene was being filed into its folder this very moment: from where it is now
                time.sleep(more)
                continue
            log.warning("movie %s: %s", id, e)
            c.execute("UPDATE x_movies SET error = ? WHERE id = ?", (f"The scenes could not be joined. {e}", id))
            c.commit()
            break
    changed(id, m["space"])
    return made


def tick() -> None:
    """What an answer that came while nothing listened (a restart) left undone, and every movie whose scenes are all
    there, joined."""
    for m in database().execute("SELECT * FROM x_movies WHERE writing IS NOT NULL").fetchall():
        take_in(m)
    for (id,) in database().execute("""SELECT id FROM x_movies m WHERE EXISTS (SELECT 1 FROM x_movie_scenes s WHERE s.movie = m.id)
                                       AND NOT EXISTS (SELECT 1 FROM x_movie_scenes s WHERE s.movie = m.id AND s.job IS NULL)""").fetchall():
        join(id)


joiner = Loop("movies", 60, tick)  # by itself after a restart; else a scene's video says so


# ---------------------------------------------------------------- a movie follows its scenes
def _said(job: str | None) -> bool:
    r = job and database().execute("SELECT m.id, m.space FROM x_movie_scenes s JOIN x_movies m ON m.id = s.movie WHERE s.job = ?", (job,)).fetchone()
    if r:
        changed(r["id"], r["space"])
    return bool(r)


@events.on("image.arrived")
def arrived(e) -> None:
    if _said(e.data.get("job")):
        joiner.wake()


@events.on("job.started")
def started(e) -> None:
    _said(e.data.get("id"))


@events.on("job.ended")
def ended(e) -> None:
    _said(e.data.get("id"))
