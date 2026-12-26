"""Who is in the pictures a movie is made from. ComfyShelf cannot tell a real person from an invented one, nor whether they
agreed to be in a movie, so it asks: once for each picture, and no scene is made from it until it is answered.

A picture made from words alone, as its workflow says, is not asked about. One made from another picture is: the person
in that one can be real."""
from __future__ import annotations

import json
import time

from app.extension import Refused, database, library, spaces

ANSWERS = ("nobody", "agreed")  # nobody real is in it, or everybody real in it agreed


def _from_words(graph: str | None) -> bool:
    try:
        nodes = [n for n in json.loads(graph or "null").values() if isinstance(n, dict)]
    except (ValueError, AttributeError):
        return False
    return bool(nodes) and not any("load" in str(n.get("class_type", "")).lower() and any(w in str(n["class_type"]).lower() for w in ("image", "video", "mask", "latent")) for n in nodes)


def unanswered(ids) -> set[int]:
    """Those of these pictures nobody has said who is in."""
    out, c = set(), database()
    for i in {x for x in ids if x is not None}:
        r = c.execute("SELECT sha256, profile, graph_json FROM images WHERE id = ?", (i,)).fetchone()
        if r is None or _from_words(r["graph_json"]):  # (one that is gone says so itself)
            continue
        if not c.execute("SELECT 1 FROM x_movie_people WHERE space = ? AND sha256 = ?", (r["profile"], r["sha256"])).fetchone():
            out.add(i)
    return out


def answer(id: int, said: str) -> None:
    if said not in ANSWERS:
        raise Refused("Say who is in the picture.")
    f, c = library.file(id), database()
    c.execute("INSERT OR REPLACE INTO x_movie_people (space, sha256, said, user, at) VALUES (?,?,?,?,?)", (spaces.current(), f["sha256"], said, spaces.user(), time.time()))
    c.commit()
