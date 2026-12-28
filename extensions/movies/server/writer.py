"""What a language model does for a movie, as asks: each is one text asked of it (x_movie_asks), handed in with what it
is for, and taken into the script when it is there (taken). Several can be on their way at once: the shots of ten scenes
are ten asks, written side by side by as many cards or as the language model server takes.

    movie     the plan, then the shots of every scene
    plan      its scenes and people, with no shots
    shots     the shots of every scene that has none
    scene     one scene again, as wished
    change    whatever scenes a wish changes
    review    what is worth changing, as a list
    idea      a story"""
from __future__ import annotations

import json
import time

from app.extension import Loop, Refused, database, events, spaces, writing

from . import director, makers, movies, script, words

WHATS = ("movie", "plan", "shots", "scene", "change", "review", "idea")


def asks(id: int) -> list[dict]:
    """What is on its way for a movie."""
    return [{"id": r["id"], "what": r["what"], "scene": r["scene"]} for r in database().execute("SELECT * FROM x_movie_asks WHERE movie = ? ORDER BY id", (id,))]


def _model(wanted: str | None) -> dict:
    every = writing.models()
    got = next((x for x in every if x["here"] and x["file"] == wanted), None) or next((x for x in every if x["here"] and not x.get("cloud")), None)  # (a cloud model writes only when it is chosen: a text never leaves by default)
    if got is None:
        raise Refused(f"Writing needs a language model, such as {every[0]['file']}.")
    return got


# what the Queue calls each thing asked of a language model: seven jobs named "Prompt helper" said nothing of whose they were
TASKS = {"movie": "Movie · Plan", "plan": "Movie · Plan", "scene": "Movie · Scene", "change": "Movie · Change", "review": "Movie · Review", "idea": "Movie · Story"}


def _ask(m, what: str, model: dict, instructions: str, text: str, length: int, scene: int | None = None, after: str | None = None, **data) -> str | None:
    """One thing asked of a language model for a movie. Its job (none: a server writes it), for the next one asked
    with it to come after."""
    c = database()
    asked = writing.ask("movie", instructions, text, model, length, task=TASKS.get(what), after=after)
    c.execute("INSERT INTO x_movie_asks (id, movie, what, scene, data) VALUES (?,?,?,?,?)", (asked["id"], m["id"], what, scene, json.dumps({"model": model["file"], **data})))
    c.execute("INSERT INTO x_movie_asked (id, movie, what, scene, model, wish, at) VALUES (?,?,?,?,?,?,?)", (asked["id"], m["id"], what, scene, model.get("label") or model["file"], data.get("wish") or "", time.time()))
    c.execute("DELETE FROM x_movie_asked WHERE movie = ? AND id NOT IN (SELECT id FROM x_movie_asked WHERE movie = ? ORDER BY id DESC LIMIT ?)", (m["id"], m["id"], KEPT))
    c.commit()
    catcher.wake()  # (a quick one can have answered before this was written down: nobody was told)
    return asked.get("job")


def direct(id: int, what: str, model: str | None = None, scene: int | None = None, wish: str = "") -> None:
    """Something asked of a language model. It is taken in when it comes."""
    c, m = database(), movies.row(id)
    if m is None:
        raise Refused("That movie no longer exists.")
    now = asks(id)
    if what != "scene" and now or any(a["scene"] in (None, scene) for a in now):
        raise Refused("This movie is being written already.")
    with_ = _model(model)
    all_ = asked_for(m, what, with_, scene, wish)
    c.execute("UPDATE x_movies SET note = NULL WHERE id = ?", (id,))
    job = None
    for a in all_:  # (each after the one before: written in their order, not the last first)
        job = _ask(m, model=with_, after=job, **a)
    movies.changed(id, m["space"])


def asked_for(m, what: str, model: dict, scene: int | None = None, wish: str = "") -> list[dict]:
    """The texts a language model is given for something: one, or one for each scene. Refused when there is nothing to ask."""
    of, told = movies.script_of(m), movies.scenes(m)
    maker, size = makers.of(m["path"])[0], model.get("size")
    one = lambda instructions, text, length, **more: [{"what": what, "instructions": instructions, "text": text, "length": int(length), **more}]  # noqa: E731
    if what in ("movie", "plan"):
        if not m["story"].strip():
            raise Refused("Write the story first.")
        long_ = of["brief"].get("seconds") or 0
        return one(director.plan(of, maker, size), m["story"].strip(), min(8000, 900 + 1.2 * len(m["story"]) / 3 + long_ * 12))
    if what == "shots":
        bare = [k for k, s in enumerate(told) if not _written(s)]
        if not bare:
            raise Refused("Every scene has its shots.")
        return _shots(of, told, bare, maker, size)
    if what == "scene":
        at = next((k for k, s in enumerate(told) if s["id"] == scene), None)
        if at is None:
            raise Refused("That scene no longer exists.")
        return _shots(of, told, [at], maker, size, wish or (words.say(of, words.CHOICES, "better") if _written(told[at]) else ""))
    if what == "change":
        if not wish.strip():
            raise Refused("Say what should change.")
        if not told:
            raise Refused("The movie has no scenes yet.")
        text = director.written(told)
        return one(director.change(of, maker, size), f"The script:\n\n{text}\n\nWhat is asked: {wish.strip()}", min(12000, 800 + len(text) / 2.5), wish=wish.strip()[:200])
    if what == "review":
        if not any(map(_written, told)):
            raise Refused("The movie has no shots to look over yet.")
        story = f"The story:\n{m['story'].strip()}\n\n" if m["story"].strip() else ""
        return one(director.review(of, maker, size), f"{story}The script:\n\n{director.written(told)}", 900)
    if what == "idea":
        return one(director.idea(of, maker, size), director.idea_asked(of), 1200)
    raise Refused("There is no such thing to ask.")


def _written(s: dict) -> bool:
    return any(x["text"].strip() for x in s["shots"])


def _shots(of: dict, told: list[dict], which: list[int], maker, size: float | None, wish: str = "") -> list[dict]:
    instructions = director.scene(of, maker, size)
    alone = not any((s.get("about") or "").strip() for s in told)  # a scene written by hand: the story says what it is about
    return [{"what": "scene", "instructions": instructions, "text": director.scene_asked(of, told, k, wish, whole=alone or len(told) == 1), "length": 1600, "scene": told[k]["id"], "wish": wish[:200]} for k in which]


KEPT = 100  # what was asked, kept for each movie


def said_so_far(id: int) -> list[dict]:
    """What was asked for a movie, the newest first: with which model, and how it went."""
    m, out = movies.row(id), []
    if m is None:
        return []
    for r in database().execute("SELECT * FROM x_movie_asked WHERE movie = ? ORDER BY id DESC", (id,)):
        got = writing.answer(r["id"], m["space"])
        if got:
            out.append({"id": r["id"], "what": r["what"], "scene": r["scene"], "model": r["model"], "wish": r["wish"], "at": r["at"], "state": got["state"], "error": got["error"]})
    return out


def said(id: int, ask: int) -> dict | None:
    """One of them whole: what the language model was told, what it was given, and its answer as it wrote it."""
    m = movies.row(id)
    r = m and database().execute("SELECT * FROM x_movie_asked WHERE movie = ? AND id = ?", (id, ask)).fetchone()
    got = r and writing.answer(ask, m["space"])
    return {"id": ask, "instructions": got["told"] or "", "text": got["source"], "answer": got["result"] or "", "error": got["error"]} if got else None


def stop(id: int) -> None:
    c, m = database(), movies.row(id)
    now = [r["id"] for r in c.execute("SELECT id FROM x_movie_asks WHERE movie = ?", (id,))]
    c.execute("DELETE FROM x_movie_asks WHERE movie = ?", (id,))
    c.commit()
    for a in now:
        writing.stop(a, m["space"])
    movies.changed(id, m["space"])


# ---------------------------------------------------------------- its answers
@events.on("prompt.rewritten")
def came(e) -> None:
    a = database().execute("SELECT * FROM x_movie_asks WHERE id = ?", (e.data["id"],)).fetchone()
    if a is not None:
        taken(a)


def taken(a) -> None:
    """An answer, once it is there, taken into the script. One that is of no use says so, and changes nothing."""
    c = database()
    m = c.execute("SELECT * FROM x_movies WHERE id = ?", (a["movie"],)).fetchone()
    got = writing.answer(a["id"], m["space"]) if m else None
    if got and got["state"] == "waiting":
        return
    if c.execute("DELETE FROM x_movie_asks WHERE id = ?", (a["id"],)).rowcount == 0 or m is None:
        return c.commit()  # taken by somebody else, or stopped
    text, data = (got or {}).get("result") or "", json.loads(a["data"])
    of = movies.script_of(m)
    note = {"movie": _plan, "plan": _plan, "scene": _scene, "change": _change, "review": _review, "idea": _idea}[a["what"]](c, m, of, a, text, data) if text else None
    if not text:
        note = (got or {}).get("error") or "The language model gave no answer."
    c.execute("UPDATE x_movies SET note = coalesce(?, note), rev = rev + 1, changed_at = ? WHERE id = ?", (note, time.time(), m["id"]))
    c.commit()
    movies.changed(m["id"], m["space"])


NO_SCRIPT = "The language model's answer was not a script. Try again, or choose another language model."


def _limits(m, of: dict) -> tuple[float, int | None]:
    return of["longest"], makers.of(m["path"])[0].shots


def _people(c, m, of: dict, people: list[dict]) -> list[dict]:
    """Those of an answer who are new, in the cast. One that is there without a look or a voice gets them."""
    cast = of["cast"]
    for p in people:
        for x in cast:
            if p["name"].lower() in (n.lower() for n in script._names(x)):
                for k in ("what", "look", "voice"):
                    if not (x.get(k) or "").strip() and p.get(k):
                        x[k] = p[k]
    cast = cast + director.added(cast, people)
    c.execute("UPDATE x_movies SET cast_ = ? WHERE id = ?", (json.dumps(cast, ensure_ascii=False), m["id"]))
    return cast


def _plan(c, m, of: dict, a, text: str, data: dict) -> str | None:
    said = director.read(text)
    if not said["scenes"]:
        return NO_SCRIPT
    movies.keep_version(m, "Before it was written")
    _people(c, m, of, said["people"])
    if said["title"] and not m["title"].strip():
        c.execute("UPDATE x_movies SET title = ? WHERE id = ?", (said["title"], m["id"]))
    c.execute("UPDATE x_movies SET review = NULL WHERE id = ?", (m["id"],))
    longest, most = _limits(m, of)
    put = []
    for s in said["scenes"]:
        put += director.fitting({"place": s["place"], "about": s["about"], "around": s["around"], "seconds": min(longest, s["seconds"]) if s["seconds"] else None, "shots": s["shots"]}, longest, most)
    movies._put_scenes(c, m["id"], put)
    if a["what"] == "movie":
        with spaces.being(m["user"], m["space"]):
            m = c.execute("SELECT * FROM x_movies WHERE id = ?", (m["id"],)).fetchone()
            told = movies.scenes(m)
            if bare := [k for k, s in enumerate(told) if not _written(s)]:
                try:
                    with_ = _model(data.get("model"))
                    job = None
                    for x in _shots(movies.script_of(m), told, bare, makers.of(m["path"])[0], with_.get("size")):
                        job = _ask(m, model=with_, after=job, **x)  # (written in their order: see direct)
                except Refused as e:
                    return str(e)
    return None


def _have(m) -> list[dict]:
    """The scenes as they are put back: by their ids."""
    return [{k: s[k] for k in ("id", "place", "about", "around", "seconds", "still", "shots")} for s in movies.scenes(m)]


def _parts(m, of: dict, s: dict, was: dict | None = None) -> list[dict]:
    """A scene of an answer as those that fit, the first of them in the place of the one there was."""
    longest, most = _limits(m, of)
    base = {"place": s["place"] or (was or {}).get("place", ""), "about": s["about"] or (was or {}).get("about", ""), "around": s["around"] or (was or {}).get("around", ""), "seconds": s["seconds"] or (was or {}).get("seconds"), "shots": s["shots"]}
    first, *more = director.fitting(base, longest, most)
    return [{**({"id": was["id"], "still": was["still"]} if was else {}), **first}, *more]


def _scene(c, m, of: dict, a, text: str, data: dict) -> str | None:
    said = director.read(text)["scenes"]
    shots = [x for s in said for x in s["shots"]]
    have = _have(m)
    at = next((k for k, s in enumerate(have) if s["id"] == a["scene"]), None)
    if at is None:
        return None
    if not shots:
        return f"Scene {at + 1} was not written: {NO_SCRIPT[0].lower()}{NO_SCRIPT[1:]}"
    if data.get("wish"):
        movies.keep_version(m, f"Before scene {at + 1} was written again")
    movies._put_scenes(c, m["id"], [*have[:at], *_parts(m, of, {"place": "", "about": "", "around": next((x["around"] for x in said if x["around"]), ""), "seconds": None, "shots": shots}, have[at]), *have[at + 1:]])
    return None


def _change(c, m, of: dict, a, text: str, data: dict) -> str | None:
    said, have = director.read(text), _have(m)
    n = len(have)
    gone = {k - 1 for k in said["removed"] if 1 <= k <= n}
    ours = {s["at"] - 1: s for s in said["scenes"] if s["at"] and 1 <= s["at"] <= n and s["shots"] and not s["new"]}
    new = [s for s in said["scenes"] if s["shots"] and (s["new"] or s["at"] is None or s["at"] > n)]
    if not gone and not ours and not new or len(gone) == n and not new:
        return "The language model changed nothing. Say it another way, or choose another language model."
    movies.keep_version(m, f"Before: {data.get('wish') or 'a change'}")
    _people(c, m, of, said["people"])
    put: list[dict] = []
    for k in range(-1, n):
        if k >= 0 and k not in gone:
            put += _parts(m, of, ours[k], have[k]) if k in ours else [have[k]]
        for s in new:
            if min(n, s["after"] if s["after"] is not None else n) == k + 1:
                put += _parts(m, of, s)
    movies._put_scenes(c, m["id"], put)
    c.execute("UPDATE x_movies SET review = NULL WHERE id = ?", (m["id"],))
    return None


def _review(c, m, of: dict, a, text: str, data: dict) -> str | None:
    found = director.findings(text, len(movies.scenes(m)))
    told = movies.scenes(m)
    c.execute("UPDATE x_movies SET review = ? WHERE id = ?", (json.dumps([{**x, "scene": told[x["scene"] - 1]["id"] if x["scene"] else None} for x in found], ensure_ascii=False), m["id"]))
    return None


def _idea(c, m, of: dict, a, text: str, data: dict) -> str | None:
    if m["story"].strip():
        movies.keep_version(m, "Before the story was written")
    c.execute("UPDATE x_movies SET story = ? WHERE id = ?", (director._THINK.sub("", text).strip().strip('"')[:60000], m["id"]))
    return None


def tick() -> None:
    """Answers that came while nothing listened (a restart)."""
    for a in database().execute("SELECT * FROM x_movie_asks").fetchall():
        taken(a)


catcher = Loop("movies-writing", 60, tick)
