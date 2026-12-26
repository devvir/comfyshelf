"""Films: a video of several scenes with the same characters, cut from one to the next as in the cinema. What is kept is
the script: the pictures of the characters and places, what holds for every scene, and each scene's own prompt and
length. Each scene is a job of its own (orders/scene.py), made from the same pictures by a template that takes several
(its shelf says scenes), so several cards make them at the same time, each is seen as soon as it is done, and one can
be made again without the others. Once every scene has its video they are joined (join), by a worker (background/films.py).

Saving the script again makes only what it changes: a scene whose words, pictures and settings are as they were keeps
its video. How each scene is doing is not stored: its job and its video say so (scenes)."""
from __future__ import annotations

import hashlib
import json
import logging
import re
import sqlite3
import time

from . import db, events, jobqueue, media, users
from .choosing import GenError
from .query import FILM
from .states import IMG, JOB

log = logging.getLogger("comfyshelf.films")
MOST = 60  # scenes of one film
KIND = "scene"  # their orders (orders/scene.py)
QUIET = "No background music."  # added to each scene, unless its music is wanted

_CALLED = re.compile(r"<?\b(picture|image|photo|imagen|foto)\s*#?(\d+)\b>?", re.I)


def _nobody() -> None:
    """Put in its place by the worker (background/films.py)."""


wake = _nobody


# ---------------------------------------------------------------- the script
def words(film: sqlite3.Row | dict, prompt: str) -> tuple[str, list[int]]:
    """A scene's whole prompt, and the pictures it is made from (their ids). Only the pictures it names, numbered anew
    in the prompt: a character who is not in the scene does not turn up in it, and fewer pictures are less work. A
    scene that names none is made from all of them."""
    pictures = json.loads(film["pictures"])
    text = " ".join(x.strip() for x in (film["common"], prompt, "" if film["music"] else QUIET) if x and x.strip())
    named = sorted({n for m in _CALLED.finditer(text) if 1 <= (n := int(m[2])) <= len(pictures)})
    if not named:
        return text, pictures
    now = {n: k for k, n in enumerate(named, 1)}
    return _CALLED.sub(lambda m: f"{m[1]} {now[int(m[2])]}" if int(m[2]) in now else m[0], text), [pictures[n - 1] for n in named]


def problem(script: dict) -> str | None:
    """What is wrong with a script, said for the person who wrote it. None: nothing."""
    scenes, n = script["scenes"], len(script["pictures"])
    if len(scenes) < 2:
        return "Write at least two scenes."
    if len(scenes) > MOST:
        return f"A film has at most {MOST} scenes."
    empty = next((k for k, s in enumerate(scenes, 1) if not s["prompt"].strip()), None)
    if empty:
        return f"Scene {empty} is empty."
    for k, s in enumerate(scenes, 1):
        for m in _CALLED.finditer(f"{script['common']} {s['prompt']}"):
            if not 1 <= int(m[2]) <= n:
                return f"Scene {k} names picture {m[2]}, and the film has {n} {'picture' if n == 1 else 'pictures'}."
    return None


def _print(film: sqlite3.Row | dict, s: sqlite3.Row | dict) -> str:
    """What a scene's video depends on, as a fingerprint: the same, the same video."""
    text, pictures = words(film, s["prompt"])
    return hashlib.sha256(json.dumps([film["path"], json.loads(film["settings"]), pictures, text, float(s["seconds"]), s["seed"]], sort_keys=True).encode()).hexdigest()[:32]


def get(c: sqlite3.Connection, fid: int, profile: int) -> sqlite3.Row | None:
    return c.execute("SELECT * FROM films WHERE id = ? AND profile = ?", (fid, profile)).fetchone()


def save(c: sqlite3.Connection, profile: int, script: dict, fid: int | None = None) -> tuple[int, list[int]]:
    """The script stored, new or changed. (the film's id, the scenes whose video has to be made: those new, changed,
    asked for again, or that have none and no job on its way). A job on its way for a scene that is now another is
    cancelled."""
    from . import context
    from .generate import random_seeds
    wrong = problem(script)
    if wrong:
        raise GenError(wrong)
    have = {r["id"] for r in c.execute(f"SELECT id FROM images WHERE profile = ? AND missing = {IMG.PRESENT} AND id IN ({','.join('?' * len(script['pictures']))})",
                                       (profile, *script["pictures"]))}
    if len(have) != len(set(script["pictures"])):
        raise GenError("One of the pictures is no longer in the gallery.")
    row = {"title": script["title"].strip(), "path": script["path"], "pictures": json.dumps(script["pictures"]), "common": script["common"].strip(), "music": int(script["music"]),
           "settings": json.dumps(script["settings"], sort_keys=True), "keep": int(script["keep"]), "changed_at": time.time()}
    if fid is None:
        w = users.current()
        fid = c.execute(f"INSERT INTO films (profile, user, created_at, {', '.join(row)}) VALUES (?, ?, ?, {', '.join('?' * len(row))})",
                        (profile, w.user["id"] if w else None, time.time(), *row.values())).lastrowid
    elif get(c, fid, profile) is None:
        raise GenError("That film no longer exists.")
    else:
        c.execute(f"UPDATE films SET {', '.join(k + ' = ?' for k in row)}, error = NULL WHERE id = ?", (*row.values(), fid))
    film, was = get(c, fid, profile), {s["id"]: s for s in scenes(c, fid)}
    make, drop, kept = [], [], set()
    for n, s in enumerate(script["scenes"], 1):
        old = was.get(s.get("id"))
        seed = s.get("seed")
        if seed is None or s.get("again"):
            seed = old["seed"] if old and s.get("seed") is None and not s.get("again") else random_seeds(1)[0]
        new = {"prompt": s["prompt"].strip(), "seconds": float(s["seconds"]), "seed": seed}
        mark = _print(film, new)
        if old:
            sid = old["id"]
            c.execute("UPDATE film_scenes SET n = ?, prompt = ?, seconds = ?, seed = ? WHERE id = ?", (n, *new.values(), sid))
            if old["mark"] == mark and old["state"] in ("adding", "waiting", "running", "done"):
                kept.add(sid)
                continue
            if old["job"] and old["state"] in ("waiting", "running"):
                drop.append(old["job"])
            c.execute("UPDATE film_scenes SET mark = ?, job = NULL, error = NULL WHERE id = ?", (mark, sid))
        else:
            sid = c.execute("INSERT INTO film_scenes (film, n, prompt, seconds, seed, mark) VALUES (?, ?, ?, ?, ?, ?)", (fid, n, *new.values(), mark)).lastrowid
        kept.add(sid)
        make.append(sid)
    gone = [s for i, s in was.items() if i not in kept]
    c.executemany("DELETE FROM film_scenes WHERE id = ?", [(s["id"],) for s in gone])
    drop += [s["job"] for s in gone if s["job"] and s["state"] in ("waiting", "running")]
    c.commit()
    if drop:
        jobqueue.cancel(c, context.comfy_client, drop, wait=False)
    changed(film)
    return fid, make


def delete(c: sqlite3.Connection, fid: int, profile: int) -> bool:
    """The script forgotten. The videos made from it stay in the gallery, and jobs on their way go on."""
    film = get(c, fid, profile)
    if film is None:
        return False
    c.execute("DELETE FROM film_scenes WHERE film = ?", (fid,))
    c.execute("DELETE FROM films WHERE id = ?", (fid,))
    c.commit()
    changed(film)
    return True


def changed(film: sqlite3.Row) -> None:
    events.emit("film.changed", film["profile"], id=film["id"])


# ---------------------------------------------------------------- how it is doing
def scenes(c: sqlite3.Connection, fid: int) -> list[dict]:
    """The film's scenes in order, each with its state, as its job and its video say: adding (its job is still to be
    added to the queue), waiting, running, done (its video is there), failed (why: error), or none (no job, no video:
    cancelled, or its video deleted). video: {id, sha256, path}."""
    adding = c.execute("SELECT 1 FROM orders WHERE kind = ? AND json_extract(request, '$.film') = ? LIMIT 1", (KIND, fid)).fetchone() is not None
    out = []
    for r in c.execute(f"""SELECT s.*, q.state AS q_state, q.error AS q_error, q.finished_at, i.id AS i_id, i.sha256 AS i_sha, i.path AS i_path
                           FROM film_scenes s LEFT JOIN queue q ON q.id = s.job
                           LEFT JOIN images i ON i.id = (SELECT id FROM images WHERE job = s.job AND kind = 'videos' AND missing = {IMG.PRESENT} ORDER BY id LIMIT 1)
                           WHERE s.film = ? ORDER BY s.n, s.id""", (fid,)):
        s = {k: r[k] for k in ("id", "film", "n", "prompt", "seconds", "seed", "mark", "job", "error")}
        s["video"] = {"id": r["i_id"], "sha256": r["i_sha"], "path": r["i_path"]} if r["i_id"] is not None else None
        s["state"] = ("done" if s["video"] else "failed" if s["error"] else ("adding" if adding else "none") if not s["job"] else
                      {JOB.WAITING: "waiting", JOB.RUNNING: "running", JOB.FAILED: "failed"}.get(r["q_state"]) or
                      ("running" if r["q_state"] == JOB.DONE and time.time() - (r["finished_at"] or 0) < 120 else "none"))  # done: its file is about to be read
        if s["state"] == "failed":
            s["error"] = s["error"] or r["q_error"]
        out.append(s)
    return out


def of_image(c: sqlite3.Connection, iid: int, profile: int) -> int | None:
    """The film an image is of: the film itself, or one of its scenes."""
    r = c.execute(f"SELECT {FILM} FROM images WHERE id = ? AND profile = ?", (iid, profile)).fetchone()
    return r[0] if r else None


# ---------------------------------------------------------------- the film itself
def script_of(film: sqlite3.Row, told: list[dict]) -> str:
    """The whole script as one text, a shot to a line: what the film is described by in the gallery."""
    lines = [film["common"]] if film["common"] else []
    return "\n\n".join([*lines, *(f"[Scene {k}] {s['prompt']}" for k, s in enumerate(told, 1))])


def _described(video: str, text: str) -> dict[str, str]:
    """The film's metadata: its first scene's (the settings all of them have), with the whole script as the prompt."""
    meta, out = media.info(video)[0], {}
    for key in ("prompt", "workflow"):
        try:
            wf = json.loads(meta.get(key) or "null")
        except ValueError:
            continue
        if not wf:
            continue
        if key == "prompt":
            for n in wf.values():
                if isinstance(n, dict) and (n.get("_meta") or {}).get("title") == "Prompt" and "value" in (n.get("inputs") or {}):
                    n["inputs"]["value"] = text
        else:
            from .routes.applying import _set
            _set(wf, {"Prompt": text}, lambda _t: None)
        out[key] = json.dumps(wf)
    return out


def join(c: sqlite3.Connection, fid: int) -> int | None:
    """The film made from its scenes' videos, when each has one and they are not the ones it was last made from: its
    id. The film made before gives way to it (to the trash, unless it is to be kept)."""
    from . import context, merging, trash
    film = c.execute("SELECT * FROM films WHERE id = ?", (fid,)).fetchone()
    told = scenes(c, fid)
    if film is None or len(told) < 2 or any(s["state"] != "done" for s in told):
        return None
    of = json.dumps([s["video"]["sha256"] for s in told])
    if film["joined"] == of:
        return None
    c.execute("UPDATE films SET joined = ?, error = NULL WHERE id = ?", (of, fid))  # said first: what fails is not tried again and again
    c.commit()
    changed(film)
    try:
        with users.being(c, film["user"], film["profile"]):
            text = script_of(film, told)
            new = merging.merge(c, film["profile"], [(s["video"]["id"], None, None) for s in told], name=_name(film),
                                metadata=_described(told[0]["video"]["path"], text))
    except (ValueError, OSError, PermissionError) as e:
        c.rollback()
        log.warning("film %s: %s", fid, e)
        c.execute("UPDATE films SET error = ? WHERE id = ?", (f"The scenes could not be joined. {e}", fid))
        c.commit()
        changed(film)
        return None
    c.execute("UPDATE films SET video = ? WHERE id = ?", (new, fid))
    c.commit()
    before = film["video"] and c.execute(f"SELECT id, sha256 FROM images WHERE id = ? AND missing = {IMG.PRESENT}", (film["video"],)).fetchone()
    if before and before["id"] != new and not film["keep"]:
        trash.delete(c, context.settings, film["profile"], [(before["id"], before["sha256"])])
    changed(film)
    return new


def _name(film: sqlite3.Row) -> str:
    """The film's file, as its title says."""
    return re.sub(r"[^\w.-]+", " ", film["title"]).strip(" .")[:80] or f"Film {film['id']}"


def tick() -> None:
    """Every film whose scenes are all there, joined."""
    c = db.connect()
    for (fid,) in c.execute("SELECT f.id FROM films f WHERE NOT EXISTS (SELECT 1 FROM film_scenes s WHERE s.film = f.id AND s.job IS NULL)").fetchall():
        join(c, fid)


def ready_or_not(job: str) -> bool:
    """Whether a job is a scene's (its film may be ready to join)."""
    return db.connect().execute("SELECT 1 FROM film_scenes WHERE job = ?", (job,)).fetchone() is not None
