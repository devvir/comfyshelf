"""Moving creations from the space you are in to another space of yours.

Yours to move to: any space you may put things in besides the one you are in (users.may_add): your own, and the
shared ones you were given. Nothing here knows who anybody is: a user with one space has nowhere to move to, and
whoever has several has them all to choose from.

A creation moves whole. Its file goes to the other space's folder (the mover files it there, in the collection it was
in), what it was given goes with it (its collection, its tags, every attribute: its own, or its prompt's where it had
none of its own), and so do its job's artifacts, unless another creation of that job stays behind. What it leaves is
left as it was: its prompt keeps what it was given here, for the creations that stay.

Not moved, and said why: one the other space already has, and one a job that has not finished is being made from."""
from __future__ import annotations

import sqlite3

from . import events, users
from .attributes import storage
from .states import ACTIVE, IMG

THERE = "The other space already has it"
IN_USE = "A job that has not finished is made from it"
FAILED = "Its file could not be moved"


class Refused(Exception):
    """Not a space this user may move things to."""


def targets(c: sqlite3.Connection, who: users.Who) -> list[dict]:
    """The spaces this user may move a creation to from where they are."""
    return [p for p in users.profiles_of(c, who.user) if p["id"] != who.profile["id"] and users.may_add(who.user, p)]


def _carry(c: sqlite3.Connection, sha: str, prompt: str | None, here: int, to: int) -> None:
    """What a creation was given, in the other space as its own: where it had none of its own here, its prompt's."""
    attrs = [a for (a,) in c.execute("""SELECT DISTINCT attr FROM attribute_values WHERE profile = ?
                                        AND ((kind = 'image' AND target = ?) OR (kind = 'prompt' AND target = ?))""", (here, sha, prompt or ""))]
    for attr in attrs:
        own = storage.image_values(c, attr, here, sha)
        storage.put(c, attr, to, "image", [sha], own if own is not None else storage.prompt_values(c, attr, here, prompt or ""))
    c.execute("DELETE FROM attribute_values WHERE profile = ? AND kind = 'image' AND target = ?", (here, sha))
    if prompt:  # its prompt is known there too (its words, for what lists and names prompts)
        c.execute("""INSERT OR IGNORE INTO prompts (profile, hash, text, negative, first_seen)
                     SELECT ?, hash, text, negative, first_seen FROM prompts WHERE profile = ? AND hash = ?""", (to, here, prompt))


def _in_use(c: sqlite3.Connection, iid: int) -> bool:
    states = ",".join(f"'{x}'" for x in ACTIVE)
    return c.execute(f"""SELECT 1 FROM submissions s JOIN queue q ON q.id = s.prompt_id
                         WHERE s.source_id = ? AND q.state IN ({states}) LIMIT 1""", (iid,)).fetchone() is not None


def move(c: sqlite3.Connection, settings, who: users.Who, ids: list[int], to: int) -> dict:
    """These creations of the space the user is in, to another of theirs. {"moved": how many, "skipped": {why: how
    many}}. Refused: `to` is not one of targets()."""
    from . import mover, prefs
    target = next((p for p in targets(c, who) if p["id"] == to), None)
    if target is None:
        raise Refused()
    here, skipped, taken = who.profile["id"], {}, []
    skip = lambda why: skipped.__setitem__(why, skipped.get(why, 0) + 1)  # noqa: E731
    for i in range(0, len(ids), 500):
        part = ids[i:i + 500]
        rows = c.execute(f"""SELECT id, sha256, prompt_hash, job FROM images
                             WHERE id IN ({','.join('?' * len(part))}) AND profile = ? AND missing = {IMG.PRESENT}""", [*part, here]).fetchall()
        for r in rows:
            if c.execute(f"SELECT 1 FROM images WHERE profile = ? AND sha256 = ? AND missing != {IMG.MISSING} LIMIT 1", (to, r["sha256"])).fetchone():
                skip(THERE)
            elif _in_use(c, r["id"]):
                skip(IN_USE)
            else:
                _carry(c, r["sha256"], r["prompt_hash"], here, to)
                c.execute("UPDATE images SET profile = ? WHERE id = ?", (to, r["id"]))
                taken.append(dict(r))
    for job in {r["job"] for r in taken if r["job"]}:  # a job's artifacts follow its creations, once none of them stays
        if not c.execute("SELECT 1 FROM images WHERE job = ? AND profile = ? LIMIT 1", (job, here)).fetchone():
            c.execute("UPDATE artifacts SET profile = ? WHERE job = ? AND profile = ?", (to, job, here))
    c.commit()
    if not taken:
        return {"moved": 0, "skipped": skipped}
    mover.move(prefs.sorted_dir(settings), settings.move_dirs, 0, log=lambda *_: None, ids=[r["id"] for r in taken])
    # a file that could not be moved is still in this space's folder, which is what says whose it is: it stays here
    home = str(users.folder(prefs.sorted_dir(settings), target)).rstrip("/") + "/"
    moved = []
    for r in taken:
        path = c.execute("SELECT path FROM images WHERE id = ?", (r["id"],)).fetchone()["path"]
        if path.startswith(home):
            moved.append(r["id"])
            continue
        _carry(c, r["sha256"], r["prompt_hash"], to, here)
        c.execute("UPDATE images SET profile = ? WHERE id = ?", (here, r["id"]))
        if r["job"]:
            c.execute("UPDATE artifacts SET profile = ? WHERE job = ? AND profile = ?", (here, r["job"], to))
        skip(FAILED)
    c.commit()
    if moved:
        events.emit("image.gone", here, ids=moved, how="moved")
    return {"moved": len(moved), "skipped": skipped}
