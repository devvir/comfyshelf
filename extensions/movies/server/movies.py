"""Movies kept, made and joined. The script is saved as it is written (save), and nothing is made until it is asked for
(make): the scenes that are new, or whose words, people or settings are not those their video was made from. Each is a
job of its own, so several cards make several at once, and each is seen as soon as it is there. When every scene has
its video they are joined (join), by a worker.

A language model is asked for one thing at a time (ask): the plan, each scene, a change, a look over the whole. Several can
be on their way together, and each is taken into the script as it comes (taken). The script as it was before is kept
(versions), so nothing it does is final.

How a scene is doing is not stored: its job and its video say so (scenes)."""
from __future__ import annotations

import hashlib
import json
import logging
import random
import re
import time
from pathlib import Path
import uuid

from app.extension import Loop, Outcome, Refused, database, events, library, queue, spaces, templates

from . import camera, makers, people, script, sense, words

log = logging.getLogger("comfyshelf.movies")
KIND = "scene"      # the kind of work (ORDERS)
CHANGED = "x.movies.changed"
MOST = 100          # scenes of a movie
LANGUAGES = ("en", "story")
CAMERA = ("size", "angle", "move", "into", "sound")  # what a shot may say besides its text
VERSIONS = 60       # of a script, kept


class Stale(Exception):
    """The movie changed elsewhere since it was read."""


# ---------------------------------------------------------------- the script
def row(id: int):
    """A movie of the space the request is in, or None."""
    return database().execute("SELECT * FROM x_movies WHERE id = ? AND space = ?", (id, spaces.current())).fetchone()


def script_of(m) -> dict:
    """A movie's row as script.py reads it."""
    maker, _ = makers.of(m["path"])
    return {"cast": json.loads(m["cast_"]), "look": m["look"], "music": bool(m["music"]), "language": m["language"], "story": m["story"], "brief": json.loads(m["brief"]),
            "official": bool(m["official"]), "longest": min(m["longest"], maker.most), "least": maker.least}


FIRST = {"path": "", "look": "", "language": "en", "settings": {}, "music": False, "keep": False, "longest": script.MAX, "official": True, "brief": {}}  # what a movie has until something is said


def defaults() -> dict:
    """What a new movie of the space starts with."""
    r = database().execute("SELECT said FROM x_movie_defaults WHERE space = ?", (spaces.current(),)).fetchone()
    return {**FIRST, **({k: v for k, v in json.loads(r["said"]).items() if k in FIRST} if r else {})}


def set_defaults(said: dict | None) -> None:
    """What new movies start with from now on; none: ComfyShelf's own."""
    c = database()
    c.execute("DELETE FROM x_movie_defaults WHERE space = ?", (spaces.current(),))
    if said:
        c.execute("INSERT INTO x_movie_defaults (space, said) VALUES (?, ?)", (spaces.current(), json.dumps({k: said[k] for k in FIRST if k in said}, ensure_ascii=False)))
    c.commit()
    events.emit(CHANGED, spaces.current(), defaults=True)


def new(title: str = "", pictures: list[int] = (), path: str = "") -> int:
    """A movie begun, with these pictures as its cast, to be named."""
    cast = [{"name": f"Person {k}", "also": [], "what": "person", "look": "", "voice": "", "picture": p} for k, p in enumerate(dict.fromkeys(pictures), 1)]
    c, now, d = database(), time.time(), defaults()
    id = c.execute("""INSERT INTO x_movies (space, user, title, cast_, path, official, created_at, changed_at, look, language, settings, music, keep, longest, brief, own_job)
                      VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                   (spaces.current(), spaces.user(), title.strip(), json.dumps(cast), d["path"] or path, int(d["official"]), now, now, d["look"], d["language"], json.dumps(d["settings"], sort_keys=True),
                    int(d["music"]), int(d["keep"]), d["longest"], json.dumps(d["brief"], ensure_ascii=False, sort_keys=True), f"movie-{uuid.uuid4().hex}")).lastrowid
    c.commit()
    changed(id, spaces.current())
    return id


# what a copy does not take from the movie it is made from: who made it and when, what a language model was doing,
# and everything already made (its video, its scenes' videos and seeds). The rest is copied, whatever is added later
_OWN = {"x_movies": {"id", "space", "user", "title", "own_job", "rev", "created_at", "changed_at", "writing", "writing_scene", "note", "review", "video", "joined", "error", "tagged"},
        "x_movie_scenes": {"id", "movie", "seed", "mark", "job", "before", "error"}}


def copy(id: int) -> int | None:
    """Another movie that starts as this one is written: its title, story, cast, settings and scenes, with nothing made
    yet. Its scenes get seeds of their own, so made as they are they come out as other takes. None: no such movie."""
    m = row(id)
    if m is None:
        return None
    c, now = database(), time.time()
    cols = lambda t: [r["name"] for r in c.execute(f"PRAGMA table_info({t})") if r["name"] not in _OWN[t]]  # noqa: E731
    taken = cols("x_movies")
    title = f"{m['title'].strip() or 'Untitled'} (copy)"
    new_ = c.execute(f"INSERT INTO x_movies (space, user, title, own_job, created_at, changed_at, {', '.join(taken)}) VALUES (?,?,?,?,?,?,{','.join('?' * len(taken))})",
                     (spaces.current(), spaces.user(), title, f"movie-{uuid.uuid4().hex}", now, now, *(m[k] for k in taken))).lastrowid
    taken = cols("x_movie_scenes")
    for s in c.execute("SELECT * FROM x_movie_scenes WHERE movie = ? ORDER BY n, id", (id,)).fetchall():
        c.execute(f"INSERT INTO x_movie_scenes (movie, seed, {', '.join(taken)}) VALUES (?,?,{','.join('?' * len(taken))})", (new_, random.randrange(2**32), *(s[k] for k in taken)))
    c.commit()
    changed(new_, spaces.current())
    return new_


def _shots(shots: list[dict]) -> str:
    """As kept. fixed: its length was typed; else it is the language model's, or none (worked out: script.estimate)."""
    return json.dumps([{"text": s["text"].strip(), **{k: v for k in CAMERA if (v := (s.get(k) or "").strip())}, "seconds": max(script.SHORTEST, float(s["seconds"])) if s.get("seconds") else None,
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
    c.execute("""UPDATE x_movies SET title=?, story=?, look=?, cast_=?, language=?, path=?, settings=?, music=?, keep=?, longest=?, brief=?, official=?, rev=rev+1, changed_at=? WHERE id=?""",
              (body["title"].strip(), body["story"], body["look"].strip(), json.dumps(body["cast"], ensure_ascii=False), body["language"] if body["language"] in LANGUAGES else "en",
               body["path"], json.dumps(body["settings"], sort_keys=True), int(body["music"]), int(body["keep"]), min(script.MOST, max(script.MIN, body["longest"])),
               json.dumps(body["brief"], ensure_ascii=False, sort_keys=True), int(body["official"]), time.time(), id))
    _put_scenes(c, id, body["scenes"])
    c.commit()
    changed(id, m["space"])
    joiner.wake()  # (where its scenes are to be may have been changed)


def _put_scenes(c, id: int, told: list[dict]) -> None:
    """These scenes, in this order: those it has (by id) changed, the others added, those left out gone, and their jobs
    with them. A field a scene does not say stays as it is."""
    had = {r["id"]: dict(r) for r in c.execute("SELECT * FROM x_movie_scenes WHERE movie = ?", (id,))}
    kept, left = set(), []  # left: the jobs nothing waits for any more
    where = script.places([s["place"] for s in told])  # "Same place and time": the place itself, as a scene is made alone
    for n, s in enumerate(told, 1):
        was = had.get(s.get("id")) if s.get("id") not in kept else None
        now = {k: s[k] if k in s else (was or {}).get(k) for k in ("about", "around", "seconds", "still", "own")}
        vals = (n, where[n - 1], (now["about"] or "").strip(), (now["around"] or "").strip(), now["seconds"], now["still"], (now["own"] or "").strip() or None, _shots(s["shots"]))
        if was:
            kept.add(was["id"])
            c.execute("UPDATE x_movie_scenes SET n = ?, place = ?, about = ?, around = ?, seconds = ?, still = ?, own = ?, shots = ?, seed = coalesce(?, seed) WHERE id = ?", (*vals, s.get("seed"), was["id"]))
            if s.get("job") and s["job"] != was["job"]:  # an earlier script, with the video it had
                c.execute("UPDATE x_movie_scenes SET seed = ?, job = ?, mark = ?, error = NULL WHERE id = ?", (s["seed"], s["job"], s["mark"], was["id"]))
                left.append(was["job"])
        else:  # (seed, job, mark: a scene that was taken out and is back, with its video)
            kept.add(c.execute("INSERT INTO x_movie_scenes (n, place, about, around, seconds, still, own, shots, movie, seed, job, mark) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                               (*vals, id, s["seed"] if s.get("seed") is not None else random.randrange(2**32), s.get("job"), s.get("mark"))).lastrowid)
    gone = [r for i, r in had.items() if i not in kept]
    c.executemany("DELETE FROM x_movie_scenes WHERE id = ?", [(r["id"],) for r in gone])
    c.commit()
    now = queue.states([j for j in (*left, *(r["job"] for r in gone)) if j])
    queue.cancel([j for j, s in now.items() if s["state"] in ("waiting", "running")])


def delete(id: int) -> bool:
    """The script gone. Its videos stay in the gallery, and what is on its way goes on."""
    m = row(id)
    if m is None:
        return False
    c = database()
    from . import writer
    writer.stop(id)
    if not library.made_by([m["own_job"]]):  # its scenes are nobody's part any more: in the gallery again
        library.back([r["job"] for r in c.execute("SELECT job FROM x_movie_takes WHERE movie = ?", (id,))])
    for table in ("x_movie_scenes", "x_movie_versions", "x_movie_asked", "x_movie_takes"):
        c.execute(f"DELETE FROM {table} WHERE movie = ?", (id,))
    c.execute("DELETE FROM x_movies WHERE id = ?", (id,))
    c.commit()
    changed(id, m["space"])
    return True


def put_aside(id: int, at: int) -> None:
    """One of what was found when it was looked over is seen to, or not wanted (-1: all)."""
    c, m = database(), row(id)
    if m is None or not m["review"]:
        return
    left = [x for k, x in enumerate(json.loads(m["review"])) if at >= 0 and k != at]
    c.execute("UPDATE x_movies SET review = ? WHERE id = ?", (json.dumps(left, ensure_ascii=False) if left else None, id))
    c.commit()
    changed(id, m["space"])


def changed(id: int, space: int) -> None:
    events.emit(CHANGED, space, id=id)


# ---------------------------------------------------------------- how it is doing
def way_of(m, of: dict) -> tuple[makers.Maker, makers.Way]:
    """The video model of a movie, and its templates: those the movie chose in place of the model's own."""
    maker, way = makers.of(m["path"])
    return maker, makers.with_(way, of["brief"].get("templates") or {})


def recipe(m, s: dict, of: dict | None = None, tell: bool = True) -> dict:
    """What a scene is made with: the template, the pictures (and the part of each that is meant), its text and its length.
    The text is the scene's own when its maker wrote one. tell: the text too (not needed to know whether it changed)."""
    of = of or script_of(m)
    maker, way = way_of(m, of)
    seen = script.pictures_of(of, s)[1]
    how = makers.start(maker, way, s, seen)
    use = [(s["still"], None)] if how == "still" else seen if how == "refs" else []
    r = script.Reading(of, s, refs=how == "refs")
    return {"how": how, "path": getattr(way, how), "pictures": use, "alone": r.alone() if how == "refs" else [], "text": (s.get("own") or "").strip() or (maker.say(r, how) if tell else ""),
            "seconds": script.length(s, of["longest"], of["least"]), "maker": maker}


SHAPES = {"wide": 16 / 9, "tall": 9 / 16, "square": 1.0, "cinema": 21 / 9, "classic": 4 / 3}


def shape_of(m) -> float | None:
    b = json.loads(m["brief"])
    if b.get("shape") == "custom" and (x := re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*[:x/]\s*(\d+(?:\.\d+)?)\s*", b.get("shape_text") or "")) and float(x[2]):
        return min(4.0, max(0.25, float(x[1]) / float(x[2])))
    return SHAPES.get(b.get("shape") or "")


def mark_of(m, s: dict, of: dict | None = None) -> str:
    """What a scene's video depends on, of all that somebody wrote or chose, as a fingerprint: the same, the same video. Not the
    text the model is given: ComfyShelf telling it better some day does not make a movie's scenes old."""
    of = of or script_of(m)
    r, b = recipe(m, s, of, tell=False), of["brief"]
    reading = script.Reading(of, s, refs=r["how"] == "refs")
    named = lambda t: reading.named(t or "", lambda i: f"<{reading.there.index(i) if i in reading.there else i}>")  # (somebody given another name is the same)  # noqa: E731
    who = [[(of["cast"][i].get(k) or "").strip() for k in ("what", "look", "voice")] + [reading.number.get(i)] for i in reading.there]
    shots = [[named(x["text"]), *((x.get(k) or "") for k in CAMERA), sec] for x, sec in zip(s["shots"], script.timed(s["shots"], of["longest"], of["least"]))]
    said = [r["path"], json.loads(m["settings"]), [[p, box] if box else p for p, box in r["pictures"]], r["alone"], r["seconds"], s["seed"], shape_of(m), of["official"], of["music"],
            [b.get(k) for k in ("kind", "kind_text", "style", "style_text", "speech", "rules")], *map(named, (of["look"], s["place"], s.get("around"), s.get("about"))), who, shots]
    if s.get("own"):  # told in words of its own: what the script says makes no difference
        said = [*said[:9], s["own"].strip()]
    elif theirs := {k: v for k, v in sorted((b.get("texts") or {}).items()) if k.split("/")[0] in words.READ}:
        said.append(theirs)
    return hashlib.sha256(json.dumps(said, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:32]


def problem(m, of: dict, s: dict, at: int) -> str | None:
    """Why a scene cannot be made, said for who wrote it. None: it can."""
    if not any(x["text"].strip() for x in s["shots"]):
        return f"Scene {at} has no shots yet."
    maker, way = way_of(m, of)
    seconds = sum(script.timed(s["shots"], of["longest"], of["least"]))
    if seconds > of["longest"]:
        return f"Scene {at} lasts {seconds:g} seconds. {f'{maker.label} makes' if of['longest'] == maker.most else 'A scene of this movie can last'} {of['longest']:g}."
    if maker.shots and len(s["shots"]) > maker.shots:
        return f"Scene {at} has {len(s['shots'])} shots. {maker.label} makes {'one shot' if maker.shots == 1 else f'up to {maker.shots} shots'} at a time."
    pictures = script.pictures_of(of, s)[1]
    if makers.start(maker, way, s, pictures) == "refs":
        if not pictures:
            return f"Scene {at} names nobody with a picture. Name somebody or some place of the cast that has one."
        try:
            most = templates.of_scenes(way.refs)
        except Refused as e:
            return str(e)
        if len(pictures) > most:
            return f"Scene {at} has {len(pictures)} people and places with a picture. A scene can have {most}."
    if people.unanswered(p for p, _ in recipe(m, s, of)["pictures"]):
        return f"Say who is in the pictures of scene {at} first."
    return None


def advice(m, of: dict, s: dict) -> str | None:
    """What may make a scene come out other than meant, though it can be made."""
    maker, way = way_of(m, of)
    if s.get("own"):
        return "The video model reads this scene in your own words. Changes to its shots do not change them."
    if maker.speaks and (k := next((k for k, x in enumerate(s["shots"], 1) if sense.wordless(x["text"])), None)):
        return f"Somebody talks in shot {k}, and the shot does not say what. Write the words in quotes, or only a murmur is heard."
    there, pictures = script.pictures_of(of, s)
    if makers.start(maker, way, s, pictures) != "words":
        return None
    bare = [of["cast"][i]["name"] for i in there if not (of["cast"][i].get("look") or "").strip()]
    if bare:
        return f"{maker.label} knows {' and '.join(bare[:3])} by words only. Say how {'they look' if len(bare) > 1 else bare[0] + ' looks'} in the cast."
    return None


def scenes(m) -> list[dict]:
    """A movie's scenes in order, each with its video and its state: adding (its job is still to be added to the queue),
    waiting, running, done, failed (error says why) or none. earlier: the video it had before, while it is made again. stale: the script has changed since its video, or its job,
    was made."""
    of = script_of(m)
    told = [{**dict(r), "shots": json.loads(r["shots"])} for r in database().execute("SELECT * FROM x_movie_scenes WHERE movie = ? ORDER BY n, id", (m["id"],))]
    jobs = [j for s in told for j in (s["job"], s["before"]) if j]
    made, now, adding = library.made_by(jobs), queue.states(jobs), queue.asked(KIND, "movie", m["id"])
    for s in told:
        s["video"], j = made.get(s["job"]), now.get(s["job"])
        s["earlier"] = made.get(s["before"])
        s["stale"] = bool(s["job"] and s["mark"] and s["mark"] != mark_of(m, s, of))
        if s["video"]:
            s["state"] = "done"
        elif s["error"]:
            s["state"] = "failed"
        elif not s["job"]:
            s["state"] = "adding" if adding and s["mark"] else "none"  # (mark: it was asked for)
        elif j and j["state"] in ("waiting", "running", "failed"):
            s["state"], s["error"] = j["state"], j["error"]
        else:  # done a moment ago: its file is about to be read
            s["state"] = "running" if j and j["state"] == "done" and time.time() - (j["ended"] or 0) < 120 else "none"
    return told


def to_make(told: list[dict]) -> list[dict]:
    return [s for s in told if s["stale"] or s["state"] in ("none", "failed")]


# ---------------------------------------------------------------- made
def make(id: int, front: bool = False, again: list[int] = ()) -> dict:
    """The scenes that need a video, queued. again: only these, whatever the others need, and one that has its video gets
    another seed: another take. Refused when one cannot be made."""
    c, m = database(), row(id)
    if m is None:
        raise Refused("That movie no longer exists.")
    told = scenes(m)
    if not told:
        raise Refused("Write a scene first.")
    of = script_of(m)
    here = library.files({x["picture"] for x in of["cast"] if x.get("picture") is not None} | {s["still"] for s in told if s["still"]})
    wanted = [s for s in told if s["id"] in again] if again else to_make(told)
    for s in wanted:
        if why := problem(m, of, s, told.index(s) + 1):
            raise Refused(why)
        if any(p not in here for p, _ in recipe(m, s, of)["pictures"]):
            raise Refused(f"A picture of scene {told.index(s) + 1} is no longer in the gallery.")
    keep_version(m, "Made")
    for s in wanted:
        seed = random.randrange(2**32) if again and s["video"] and not s["stale"] else s["seed"]
        c.execute("UPDATE x_movie_scenes SET job = NULL, before = ?, error = NULL, seed = ?, mark = ? WHERE id = ?",
                  (s["job"] if s["video"] else s["before"], seed, mark_of(m, {**s, "seed": seed}, of), s["id"]))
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
            how = recipe(m, s, of)

            def kept(pid, sid=sid, mark=mark_of(m, s)):
                c.execute("UPDATE x_movie_scenes SET job = ?, mark = ?, error = NULL WHERE id = ?", (pid, mark, sid))
                c.execute("INSERT OR IGNORE INTO x_movie_takes (job, movie, scene) VALUES (?,?,?)", (pid, m["id"], sid))
            try:
                jobs.append(templates.job(how["path"], [p for p, _ in how["pictures"]], {**json.loads(m["settings"]), "Prompt": how["text"], "Seconds": how["seconds"], **how["maker"].seconds(how["seconds"])}, s["seed"],
                                          f"Scene {s['n']}{' · ' + m['title'] if m['title'] else ''}", also=kept, boxes=[b for _, b in how["pictures"]], shape=shape_of(m), alone=tuple(how["alone"])))
            except Refused as e:
                why = str(e)
                c.execute("UPDATE x_movie_scenes SET error = ? WHERE id = ?", (why, sid))
                wrong[why] = wrong.get(why, 0) + 1
        c.commit()
        ids = queue.send(jobs)
        changed(m["id"], m["space"])
        return Outcome(len(ids), 0, sum(wrong.values()), wrong)


# ---------------------------------------------------------------- as it was
SAID = ("title", "story", "look", "language", "cast_", "brief")


def keep_version(m, why: str) -> None:
    """The script as it is now, kept (nothing when it is as it was last kept). The newest VERSIONS stay."""
    c = database()
    told = [dict(r) for r in c.execute("SELECT id, place, about, around, seconds, still, own, shots, seed, job, mark FROM x_movie_scenes WHERE movie = ? ORDER BY n, id", (m["id"],))]
    if not told and not m["story"].strip():
        return
    now = json.dumps({**{k: m[k] for k in SAID}, "scenes": told}, ensure_ascii=False, sort_keys=True)
    last = c.execute("SELECT id, script FROM x_movie_versions WHERE movie = ? ORDER BY id DESC LIMIT 1", (m["id"],)).fetchone()
    if last and last["script"] == now:
        c.execute("UPDATE x_movie_versions SET at = ?, why = ? WHERE id = ?", (time.time(), why, last["id"]))
    else:
        c.execute("INSERT INTO x_movie_versions (movie, at, why, script) VALUES (?,?,?,?)", (m["id"], time.time(), why, now))
        c.execute("DELETE FROM x_movie_versions WHERE movie = ? AND id NOT IN (SELECT id FROM x_movie_versions WHERE movie = ? ORDER BY id DESC LIMIT ?)", (m["id"], m["id"], VERSIONS))
    c.commit()


def versions(id: int) -> list[dict]:
    """How the script was before each change, the newest first."""
    return [{"id": r["id"], "at": r["at"], "why": r["why"], "scenes": r["n"]} for r in database().execute(
        "SELECT id, at, why, json_array_length(script, '$.scenes') AS n FROM x_movie_versions WHERE movie = ? ORDER BY id DESC", (id,))]


def go_back(id: int, version: int | None = None) -> None:
    """The script as it was then (the last change undone, when none is named). How it is now is kept too. A scene that is back
    has the video it had."""
    c, m = database(), row(id)
    if m is None:
        raise Refused("That movie no longer exists.")
    v = c.execute("SELECT * FROM x_movie_versions WHERE movie = ? AND (? IS NULL OR id = ?) ORDER BY id DESC LIMIT 1", (id, version, version)).fetchone()
    if v is None:
        raise Refused("That version no longer exists.")
    was = json.loads(v["script"])
    if version is None:  # undone: gone from the list, or the next undo would bring it back
        c.execute("DELETE FROM x_movie_versions WHERE id = ?", (v["id"],))
    else:
        keep_version(m, "Before going back")
    c.execute(f"UPDATE x_movies SET {', '.join(f'{k} = ?' for k in SAID)}, review = NULL, note = NULL, rev = rev + 1, changed_at = ? WHERE id = ?", (*(was[k] for k in SAID), time.time(), id))
    _put_scenes(c, id, [{**s, "shots": json.loads(s["shots"])} for s in was["scenes"]])
    c.commit()
    changed(id, m["space"])


# ---------------------------------------------------------------- joined
def _name(m) -> str:
    return re.sub(r"[^\w.-]+", " ", m["title"]).strip(" .")[:80] or f"Movie {m['id']}"


def text_of(m, told: list[dict]) -> str:
    """The whole script as one text: what the movie is described by in the gallery."""
    parts = [m["look"]] if m["look"] else []
    for k, s in enumerate(told, 1):
        shots = [f"{camera.label(x)}. {x['text']}" if camera.label(x) else x["text"] for x in s["shots"]]
        parts.append("\n".join([f"[Scene {k}] {s['place']}".rstrip(), *shots]))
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
                before = library.files([m["video"]]).get(m["video"]) if m["video"] else None
                # it is given what the movie before it had: its stars, its tags
                made = library.join([(s["video"], None, None) for s in told], name=_name(m), metadata=library.metadata(told[0]["video"]["path"], text_of(m, told)),
                                    job=m["own_job"], like=before["sha256"] if before else None)
                c.execute("UPDATE x_movies SET video = ?, tagged = ? WHERE id = ?", (made, made if before and m["tagged"] == before["id"] else None, id))
                c.commit()
                if before and before["id"] != made and not m["keep"]:
                    library.trash(before)
            break
        except (ValueError, OSError, PermissionError) as e:
            c.rollback()
            # a scene was being filed into its folder this very moment: its file is gone from where it was, and where it
            # is now is said a moment after (the file moves first). Read again then, and from where it is
            moving = any(not Path(s["video"]["path"]).is_file() for s in told)
            if more and moving:
                time.sleep(more)
            now = scenes(m)
            if more and all(s["video"] for s in now) and (moving or [s["video"]["path"] for s in now] != [s["video"]["path"] for s in told]):
                told = now
                if not moving:
                    time.sleep(more)
                continue
            log.warning("movie %s: %s", id, e)
            c.execute("UPDATE x_movies SET error = ? WHERE id = ?", (f"The scenes could not be joined. {e}", id))
            c.commit()
            break
    changed(id, m["space"])
    return made


TAGS = {"movie_tags": ["Movie"], "scene_tags": ["Movie", "Scene"]}  # what a movie and its scenes are given, until it says otherwise


def tags_of(m, which: str) -> list[str]:
    said = json.loads(m["brief"]).get(which)
    return TAGS[which] if said is None else said


def finished(m) -> bool:
    """Whether a movie is made of the videos its scenes have now, and is in the gallery. One of a single scene is that scene."""
    jobs = [r["job"] for r in database().execute("SELECT job FROM x_movie_scenes WHERE movie = ? ORDER BY n, id", (m["id"],))]
    made = library.made_by(j for j in jobs if j)
    if not jobs or any(j not in made for j in jobs):
        return False
    return len(jobs) == 1 or bool(m["video"] and m["joined"] == json.dumps([made[j]["sha256"] for j in jobs]) and library.files([m["video"]]))


def gather(id: int) -> None:
    """The scenes of a movie that is finished, made a part of it: they are its artifacts, and leave the gallery unless the movie
    says they stay. The takes before are there too, after them. Done once for the videos it is made of."""
    c = database()
    m = c.execute("SELECT * FROM x_movies WHERE id = ?", (id,)).fetchone()
    if m is None or not m["video"] or not finished(m):
        return
    stay, was = json.loads(m["brief"]).get("scenes") == "gallery", json.loads(m["gathered"] or "null")
    if was == [m["joined"], stay]:
        return
    now = [(r["id"], r["job"]) for r in c.execute("SELECT id, job FROM x_movie_scenes WHERE movie = ? ORDER BY n, id", (id,))]
    if len(now) < 2:
        return
    nth, jobs = {sid: k for k, (sid, _) in enumerate(now, 1)}, {j for _, j in now}
    others = [(r["job"], f"Scene {nth[r['scene']]}, earlier take" if r["scene"] in nth else "Removed scene")
              for r in c.execute("SELECT job, scene FROM x_movie_takes WHERE movie = ? ORDER BY rowid", (id,)) if r["job"] not in jobs]
    with spaces.being(m["user"], m["space"]):
        c.execute("UPDATE images SET job = ? WHERE id = ? AND job IS NOT ?", (m["own_job"], m["video"], m["own_job"]))  # (one joined before this was)
        c.commit()
        # one of its scenes that somebody put back in the gallery stays there, but when it is said where they are to be
        library.gather(m["own_job"], [*((j, f"Scene {k}") for k, (_, j) in enumerate(now, 1)), *others], stay, clear=bool(was) and was[1] != stay)
        if stay and was and not was[1]:
            library.show([j for _, j in now])
    c.execute("UPDATE x_movies SET gathered = ? WHERE id = ?", (json.dumps([m["joined"], stay]), id))
    c.commit()
    changed(id, m["space"])


def tag() -> None:
    """The videos made for movies and the movies themselves, given their tags, once each: a tag taken off stays off."""
    c = database()
    new = c.execute("SELECT t.job, m.* FROM x_movie_takes t JOIN x_movies m ON m.id = t.movie WHERE t.tagged = 0").fetchall()
    made = library.made_by(r["job"] for r in new)
    for m in new:
        f = made.get(m["job"])
        if f is None:
            continue
        if "artifact" not in f.keys():
            with spaces.being(m["user"], m["space"]):
                library.tag([f["id"]], tags_of(m, "scene_tags"))
        c.execute("UPDATE x_movie_takes SET tagged = 1 WHERE job = ?", (m["job"],))
    for m in c.execute("SELECT * FROM x_movies WHERE video IS NOT NULL AND tagged IS NOT video").fetchall():
        theirs = tags_of(m, "movie_tags")
        with spaces.being(m["user"], m["space"]):  # (it was given what its first scene had)
            library.tag([m["video"]], theirs, [t for t in tags_of(m, "scene_tags") if t.lower() not in {x.lower() for x in theirs}])
        c.execute("UPDATE x_movies SET tagged = video WHERE id = ?", (m["id"],))
    c.commit()


def join_again(id: int) -> None:
    """The movie joined from the videos its scenes have, though it was already: its video is gone."""
    c, m = database(), row(id)
    if m is None:
        raise Refused("That movie no longer exists.")
    c.execute("UPDATE x_movies SET joined = NULL, gathered = NULL, error = NULL WHERE id = ?", (id,))
    c.commit()
    joiner.wake()
    changed(id, m["space"])


def holds(jobs: list[str]) -> set[str]:
    """Which of these are a movie's own: its scenes are kept while there is the movie, whatever becomes of the joined video."""
    return {r[0] for i in range(0, len(jobs), 500) for r in database().execute(f"SELECT own_job FROM x_movies WHERE own_job IN ({','.join('?' * len(jobs[i:i + 500]))})", jobs[i:i + 500])}


def tick() -> None:
    """Every video given its tags, and every movie whose scenes are all there joined, with its scenes a part of it."""
    tag()
    for (id,) in database().execute("""SELECT id FROM x_movies m WHERE EXISTS (SELECT 1 FROM x_movie_scenes s WHERE s.movie = m.id)
                                       AND NOT EXISTS (SELECT 1 FROM x_movie_scenes s WHERE s.movie = m.id AND s.job IS NULL)""").fetchall():
        try:
            join(id)
            tag()
            gather(id)
        except OSError as e:  # a file on its way to its folder: at the next round
            log.warning("the scenes of movie %s: %s", id, e)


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
