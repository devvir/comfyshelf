"""The language model that turns a story into scenes and shots, or writes one scene again: what it is told, and its
answer read. It writes with the names of the cast, as a person would, and its answer is a script anybody can edit."""
from __future__ import annotations

import re

from . import script

ANSWER = """Answer with the script only, in exactly this form, each on its own line:

SCENE: the place and the time of day, in a few words
SHOT 4s: the kind of shot, then what happens
SHOT 3s: ...
SCENE: ...

When somebody or something important in the story is not in the cast, add a line for each before the first scene:
PERSON: name, what they are in one word (man, woman, girl, boy, dog, car...), how they look"""

DIRECT = """You are a film director. You turn a story into a script for a video model that makes one scene at a time.

{cast}

How to divide it:
- A scene is one place at one time. A new scene starts when the place or the time changes, and only then. A conversation
  stays in one scene.
- A scene lasts from {min:g} to {max:g} seconds. A longer one is divided where the action allows it, and each part is a
  scene that says the place again.
- A scene is made of shots. A shot is one take of the camera. Cut as films do: show the place first, go close for a face
  or a detail, cut to whoever speaks or reacts. Most shots last from 2 to 5 seconds.
- Give each shot the seconds it needs. Somebody says about two or three words in a second. "A few seconds" is what fits
  the rest of the scene.

How to write a shot:
- Start with the kind of shot: wide shot, medium shot, close-up, over the shoulder.
- Then who does what and how, and what the camera does if it moves.
- Always call people, places and things by their names, exactly as they are in the cast. Never "she", "the man" or
  "the same room": each shot is read alone.
- Do not describe how somebody in the cast looks. That is known.
- What somebody says is in double quotes, with who says it: Paula says: "You came."
- Sounds that matter are said at the end of the shot: Sound: rain on the window.
{language}

Keep everything the story tells, in its order. Where the story leaves something out that a film has to show, fill it in
as a good film would: how somebody gets there, a look, a reaction. Do not change what happens.

""" + ANSWER

AGAIN = """You are a film director. You write one scene of a script again, for a video model that makes a scene at a time.

{cast}

The scene lasts from {min:g} to {max:g} seconds in all and stays in one place. It is made of shots, one take of the camera
each, most of 2 to 5 seconds. Start each with the kind of shot (wide shot, medium shot, close-up, over the shoulder), then
who does what. Call people, places and things by their names, exactly as they are in the cast. What somebody says is in
double quotes, with who says it.
{language}

Do what you are asked for and leave the rest of the scene as it is.

""" + ANSWER.split("\n\nWhen somebody")[0]

_LANGUAGE = {"en": "- Write in English, whatever language the story is in. What somebody says stays in the language it is said in.",
             "story": "- Write in the language of the story."}


def _cast(cast: list[dict]) -> str:
    if not cast:
        return "The cast: nobody yet. Give everybody in the story a name."
    lines = []
    for m in cast:
        also = f" (also called {', '.join(m['also'])})" if m.get("also") else ""
        about = ", ".join(x for x in ((m.get("what") or "").strip(), (m.get("look") or "").strip()) if x)
        lines.append(f"- {m['name']}{also}{': ' + about if about else ''}")
    seen = [m["name"] for m in cast if m.get("picture") is not None]
    rule = f"\n\nEvery scene names at least one of these: {', '.join(seen)}." if seen else ""
    return "The cast:\n" + "\n".join(lines) + rule


def instructions(movie: dict, again: bool = False) -> str:
    return (AGAIN if again else DIRECT).format(cast=_cast(movie["cast"]), min=script.MIN, max=movie.get("longest") or script.MAX, language=_LANGUAGE.get(movie.get("language") or "en", _LANGUAGE["en"]))


def one_scene(scene: dict, wish: str, longest: float = script.MAX) -> str:
    """A scene as it is, and what is wanted of it."""
    lines = [f"SCENE: {scene['place']}", *(f"SHOT {sec:g}s: {s['text']}" for s, sec in zip(scene["shots"], script.timed(scene["shots"], longest)))]
    return "\n".join(lines) + f"\n\nWhat is asked: {wish.strip()}"


# ---------------------------------------------------------------- its answer
_LEAD = r"^[\s*#>\-•\d.)]*\**\s*"  # a small model decorates: "**SCENE 2:**", "1. SHOT", "- SHOT"
_SCENE = re.compile(_LEAD + r"scene\b\s*\d*\s*\**\s*[:.\-–—]\s*\**\s*(.*)$", re.I)
_SHOT = re.compile(_LEAD + r"shot\b\s*(?:#?\d+\s*[,;:\-–(]\s*|\d+\s+(?=\d))?\(?\s*(?:(\d+(?:[.,]\d+)?)\s*s(?:ec\w*)?\.?)?\s*\)?\s*\**\s*[:\-–—]\s*\**\s*(.*)$", re.I)
_PERSON = re.compile(_LEAD + r"(?:person|people|character|thing|place)\b\s*\**\s*:\s*\**\s*(.+)$", re.I)


def read(text: str, longest: float = script.MAX) -> tuple[list[dict], list[dict]]:
    """(the people it adds, the scenes) of an answer. A line that is none of these goes on with the one before."""
    people: list[dict] = []
    scenes: list[dict] = []
    for line in (text or "").splitlines():
        line = line.strip()
        if not line or set(line) <= set("-=*_ "):
            continue
        if m := _SHOT.match(line):
            if not scenes:
                scenes.append({"place": "", "shots": []})
            sec = float(m[1].replace(",", ".")) if m[1] else None
            scenes[-1]["shots"].append({"text": _clean(m[2]), "seconds": sec, "fixed": False})
        elif m := _SCENE.match(line):
            scenes.append({"place": _clean(m[1]), "shots": []})
        elif not scenes and (m := _PERSON.match(line)):
            name, _, rest = _clean(m[1]).partition(",")
            what, _, look = rest.strip().partition(",")
            if name.strip():
                people.append({"name": name.strip()[:60], "what": what.strip().lower()[:30], "look": look.strip()[:400]})
        elif scenes and scenes[-1]["shots"]:
            last = scenes[-1]["shots"][-1]
            last["text"] = f"{last['text']} {_clean(line)}".strip()
        elif scenes:
            scenes[-1]["place"] = f"{scenes[-1]['place']} {_clean(line)}".strip()
    for s in scenes:
        s["shots"] = [{**x, "seconds": script.half(x["seconds"] or script.estimate(x["text"]))} for x in s["shots"] if x["text"]]
    return people, [part for s in scenes if s["shots"] for part in _fitting(s, longest)]


def _fitting(scene: dict, longest: float) -> list[dict]:
    """A scene the model made too long, as scenes that fit. A little over is shortened instead (script.timed)."""
    if sum(x["seconds"] for x in scene["shots"]) <= longest * 1.35:
        return [scene]
    return [{"place": scene["place"], "shots": shots} for shots in script.parted(scene["shots"], longest)]


def _clean(text: str) -> str:
    return re.sub(r"\*\*|__", "", text).strip().strip("*").strip()


def added(cast: list[dict], people: list[dict]) -> list[dict]:
    """The people of an answer who are not in the cast yet, as members without a picture."""
    have = {n.lower() for m in cast for n in script._names(m)}
    out = []
    for p in people:
        if p["name"].lower() not in have:
            have.add(p["name"].lower())
            out.append({"name": p["name"], "also": [], "what": p["what"], "look": p["look"], "voice": "", "picture": None})
    return out
