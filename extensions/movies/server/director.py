"""What the language model that writes a movie is asked, and its answers read. It never sees more than it needs: first
it plans the movie (plan: its scenes, who is in them, what happens), then writes the shots of each scene on its own
(scene), several at a time when there is where to. So a long movie is many short answers, each shown as it comes, and a
small model does well enough. It can also change what is written (change), look it over for what is missing (review),
and make up a story (idea).

Its answers are plain lines that anybody could write by hand, and what it writes is a script like any other. The model
knows what a comedy is: it is told what kind of movie this is, and the craft of it (kinds/) in full only when it is a
small one, which forgets it otherwise (brief)."""
from __future__ import annotations

import re

from . import camera, guides, script
from .makers import Maker

SMALL = 20  # billions of parameters: a model with fewer gets the notes on the craft
PACES = {"calm": "Take time: few cuts, shots of 4 to 8 seconds.", "normal": "", "take": "No cuts: every scene is ONE shot, however long. The camera moves to what matters instead: it follows, pushes in, turns to whoever speaks.", "fast": "Fast: many cuts, shots of 1 to 2.5 seconds."}
FREEDOMS = {
    "close": "Stay with the story as it is told. Add only what the camera needs to show it: where people are, how they move, the sounds. No new events, no new lines.",
    "fill": "Keep everything the story tells, in its order. Fill in what it leaves out and a film has to show: how somebody gets there, what they feel, what they say when it is obvious (somebody who falls says \"Ouch!\").",
    "free": "The story is where you start. Make it a better film: add moments, lines, complications and an ending, as long as it is still that story.",
}
RULES = "The movie is for a general audience, with no adult content."
LANGUAGE = {"en": "Write in English, whatever language the story is in.", "story": "Write in the language of the story."}

# ---------------------------------------------------------------- what it is told of the movie


def _list(terms) -> str:
    return ", ".join(t.label.lower() for t in terms if t.id != "cut")


def _cast(cast: list[dict]) -> str:
    named = [m for m in cast if (m.get("name") or "").strip()]
    if not named:
        return "The cast: nobody yet. Give everybody in the story a name."
    lines = []
    for m in named:
        also = f" (also called {', '.join(m['also'])})" if m.get("also") else ""
        about = ", ".join(x for x in ((m.get("what") or "").strip(), (m.get("look") or "").strip()) if x)
        lines.append(f"- {m['name']}{also}{': ' + about if about else ''}{' (has a picture)' if m.get('picture') is not None else ''}")
    return "The cast:\n" + "\n".join(lines)


def brief(movie: dict, maker: Maker, size: float | None = None) -> str:
    """The movie in a few lines: what kind it is, how it looks and feels, how fast it is, how much may be made up, and
    what the video model can do. size: the language model's, in billions of parameters (None: not known, a small one)."""
    b, out = movie.get("brief") or {}, []
    kind, style = guides.kinds().get(b.get("kind") or ""), guides.styles().get(b.get("style") or "")
    help_ = b.get("help") or "auto"
    notes = kind and (help_ == "full" or help_ == "auto" and (size or 0) < SMALL)
    if b.get("kind") == "custom" and b.get("kind_text"):
        out.append(f"Type of movie: {b['kind_text'].strip()}")
    elif kind:
        out.append(f"Type of movie: {kind.label}" + (f"\n{kind.text}" if notes else ". Write, frame, light, cut and sound it as the best ones are."))
    if b.get("style") == "custom" and b.get("style_text"):
        out.append(f"How it looks: {b['style_text'].strip()}")
    elif style:
        out.append(f"How it looks: {style.words}")
    if (b.get("tone") or "").strip():
        out.append(f"What its maker is after: {b['tone'].strip()}")
    if (movie.get("look") or "").strip():
        out.append(f"True of every scene (do not repeat it): {movie['look'].strip()}")
    pace = b.get("pace_text", "").strip() if b.get("pace") == "custom" else PACES.get(b.get("pace") or "", "")
    if pace:
        out.append(f"Pace: {pace}")
    out.append(f"The video model: {maker.guide} A scene lasts from {maker.least:g} to {_longest(movie, maker):g} seconds.")
    return "\n\n".join(out)


def _longest(movie: dict, maker: Maker) -> float:
    return min(movie.get("longest") or maker.best, maker.most)


def _speech(movie: dict) -> str:
    spoken = ((movie.get("brief") or {}).get("speech") or "").strip()
    return (LANGUAGE.get(movie.get("language") or "en", LANGUAGE["en"])
            + (f" What people say is in {spoken}." if spoken else " What people say stays in the language of the story."))


# ---------------------------------------------------------------- the forms of its answers
PLAN_FORM = """Answer in exactly this form, with nothing before or after:

TITLE: a short title
PERSON: name | man, woman, boy, girl, dog, car, place... | how they look, in one line: age, build, hair, clothes | how their voice sounds
SCENE 12s: the place and the time of day | what happens in it, from its start to its end, in two or three sentences | who and what else is there, and what they do meanwhile

One PERSON line for everybody and every important thing or place that is not in the cast yet, then one SCENE line for each scene. Its last part is what fills the place: "about fifteen students and teachers walk past in both directions, some stop to talk". A place that is empty says so."""

SHOTS_FORM = """Answer in exactly this form, with nothing before or after: one line for who and what else is in the place, then one line for each shot.

AROUND: about ten customers eat and talk at the other tables, a waiter goes past with a tray
SHOT 3s | close-up, low angle, push in | Paula looks up and freezes. Paula says: "You came." | a spoon falls on the floor

The four parts of a shot are: its seconds, the camera, what happens and is said, what is heard besides the voices."""

CAMERA = f"""The camera is one size, and when it helps an angle and a move:
- size: {_list(camera.SIZES)}
- angle: {_list(camera.ANGLES)}
- move: {_list(camera.MOVES)}
- a shot that does not begin with a plain cut says how: {_list(camera.BEGINS)}"""

HOW = """How to write a shot:
- Say who does what, step by step, as it can be seen. Feelings are faces, hands and pauses.
- Who moves says where to and which side of them is seen: "Ana walks down the hallway towards the camera, her face to us", "George walks away, his back to us". People walk forwards.
- Two people who meet come from two places: "Ana comes from the far end of the hallway towards the camera. George comes in beside the camera and walks towards her. They stop face to face." Never "in the opposite direction": a video model makes somebody walk backwards.
- A touch says what it is between these people, who touches what, and how briefly: "They greet as colleagues do, with one quick kiss on the cheek, and step back."
- After a cut the video model forgets who was there. A shot names everybody who is in its frame, and where each one is: "George, at the left by the lockers".
- Each thing happens once. A shot goes on from where the one before it ended, and never shows it again.
- A crowd is people doing things: say about how many, and what they do. The line AROUND says it for the whole scene, so a shot does not repeat it.
- Call people, places and things by their names, exactly as in the cast. Never "she", "the man" or "the same room": each shot is read alone. Do not describe how somebody of the cast looks.
- What somebody says is in double quotes, with who says it and how: Paula says quietly: "You came."
- Whoever talks has words. Never "they talk" or "they discuss the exam": the video model makes up a language. Write the lines.
- Give every shot the seconds it needs: about two and a half words are said in a second, and a reaction needs one.
- Do not leave the obvious out: somebody who falls cries out, a door that shuts is heard, whoever is spoken to reacts."""


# ---------------------------------------------------------------- what is asked
def plan(movie: dict, maker: Maker, size: float | None = None) -> str:
    b = movie.get("brief") or {}
    long_ = b.get("seconds")
    length = (f"The whole movie lasts about {_time(long_)}: about {max(1, round(long_ / min(12, _longest(movie, maker))))} scenes." if long_
              else "The movie is as long as its story needs and no longer. A few sentences are one or two scenes.")
    return f"""You are a film director and screenwriter. You plan a short movie, scene by scene. Somebody else writes the shots after you.

{brief(movie, maker, size)}

{_cast(movie["cast"])}

How to plan it:
- A scene is one place at one time. A new one starts when the place or the time changes, or when this one would be longer than a scene can be.
- {length}
- Work out how long each scene takes, by how much happens in it and how much is said.
- {FREEDOMS.get(b.get("freedom") or "fill", FREEDOMS["fill"])}
- Every scene moves the story: something is different at its end. The first one catches us, the last one ends it.
- {_speech(movie)}
- {RULES}

{PLAN_FORM}"""


def scene(movie: dict, maker: Maker, size: float | None = None) -> str:
    shots = "exactly ONE shot" if maker.shots == 1 else f"at most {maker.shots} shots" if maker.shots else "as many shots as it needs"
    talk = "" if maker.speaks else "\n- The movie has no sound. Nobody is heard: tell it with what is seen."
    return f"""You are a film director. You write the shots of one scene of a movie. A shot is one take of the camera.

{brief(movie, maker, size)}

{_cast(movie["cast"])}

The scene has {shots}. Cut as films do: show where we are, go close for a face or a detail, cut to whoever speaks or reacts.

{HOW}{talk}
- {FREEDOMS.get((movie.get("brief") or {}).get("freedom") or "fill", FREEDOMS["fill"])}
- {_speech(movie)}
- {RULES}

{CAMERA}

{SHOTS_FORM}"""


def scene_asked(movie: dict, scenes: list[dict], at: int, wish: str = "", whole: bool = False) -> str:
    """One scene to be written, with the others around it. wish: what should be different from how it is now. whole: the
    story too (nothing else says what happens in it)."""
    s, out = scenes[at], []
    if whole and (movie.get("story") or "").strip():
        out.append(f"The story:\n{movie['story'].strip()}")
    if len(scenes) > 1:
        out.append("The scenes of the movie:\n" + "\n".join(f"{k}. {_line(x)}{'   <- this one' if k - 1 == at else ''}" for k, x in enumerate(scenes, 1)))
    seconds = s.get("seconds")
    out.append(f"Write scene {at + 1}: {_line(s)}" + (f"\nIt lasts about {seconds:g} seconds." if seconds else ""))
    if wish.strip():
        out.append("As it is now:\n" + shots_text(s) + f"\n\nWrite it again with this change, and leave the rest as it is: {wish.strip()}")
    return "\n\n".join(out)


def _line(s: dict) -> str:
    about = (s.get("about") or "").strip() or " ".join(x["text"] for x in s["shots"])[:300]
    return " | ".join(x for x in ((s.get("place") or "").strip(), about, (s.get("around") or "").strip()) if x) or "nothing yet"


def shots_text(s: dict) -> str:
    out = [f"AROUND: {s['around'].strip()}"] if (s.get("around") or "").strip() else []
    for x in s["shots"]:
        sec = x.get("seconds") or script.estimate(x["text"])
        out.append(f"SHOT {sec:g}s | {camera.label(x)} | {x['text']}" + (f" | {x['sound']}" if x.get("sound") else ""))
    return "\n".join(out)


def written(scenes: list[dict]) -> str:
    """The whole script, as it is changed and looked over."""
    return "\n\n".join(f"SCENE {k}{f' {t:g}s' if (t := s.get('seconds')) else ''}: {s.get('place') or ''} | {s.get('about') or ''}\n{shots_text(s)}".rstrip() for k, s in enumerate(scenes, 1))


def change(movie: dict, maker: Maker, size: float | None = None) -> str:
    return f"""You are a film director. You change the script of a movie as its maker asks.

{brief(movie, maker, size)}

{_cast(movie["cast"])}

{HOW}
- {_speech(movie)}
- {RULES}

{CAMERA}

Answer with the scenes that change and nothing else, each one whole, in this form:

SCENE 2 12s: the place and the time of day | what happens in it
AROUND: who and what else is there, and what they do meanwhile
SHOT 3s | close-up, push in | Paula looks up. Paula says: "You came." | rain
SHOT 2s | medium shot | George sits down. | a chair

A scene that is new says after which one it comes: NEW SCENE AFTER 2 10s: ... with its shots. (AFTER 0: before the first.)
A scene that goes: REMOVE SCENE 3
Somebody new: PERSON: name | man, woman, dog, place... | how they look | how their voice sounds
Scenes that stay as they are: do not write them."""


def review(movie: dict, maker: Maker, size: float | None = None) -> str:
    return f"""You are an experienced film editor. You look over the script of a movie before it is filmed, because filming is slow and expensive.

{brief(movie, maker, size)}

{_cast(movie["cast"])}

Look for what an audience would notice:
- something missing: a reaction, how somebody got there, a sound, an ending
- somebody or something that appears, disappears or changes with no reason between scenes
- too much for the seconds it has, or too little
- a line nobody would say, a joke or a scare without its beat
- a place that should be full and is empty, or people whose way of moving or greeting could be taken wrong
- what does not fit the type of movie or what its maker is after

Answer with one line for each thing worth changing, the most important first, at most 8, in exactly this form:

SCENE 2 | what is wrong, in one sentence | what to do about it, in one sentence

If nothing is worth changing, answer: GOOD"""


def idea(movie: dict, maker: Maker, size: float | None = None) -> str:
    b = movie.get("brief") or {}
    long_ = b.get("seconds") or 40
    return f"""You make up stories for short movies.

{brief(movie, maker, size)}

{_cast(movie["cast"])}

Write one story for a movie of about {_time(long_)}: original, simple to film, with few people and few places, a beginning that catches us, a turn and an ending. Tell it plainly, as you would tell it to a friend, with the important lines in quotes. Between 60 and {max(90, min(400, int(long_ * 3)))} words. {RULES}

Answer with the story only: no title, no notes."""


def idea_asked(movie: dict) -> str:
    story = (movie.get("story") or "").strip()
    if story:
        return f"Make a better, fuller story of this one. Keep its people, its idea and its language:\n\n{story}"
    language = ((movie.get("brief") or {}).get("speech") or "").strip()
    return "Surprise me." + (f" Write it in {language}." if language else "")


def _time(s: float) -> str:
    return f"{s:g} seconds" if s < 90 else f"{s / 60:.1f}".rstrip("0").rstrip(".") + " minutes"


# ---------------------------------------------------------------- its answers
_LEAD = r"^[\s*#>\-•\d.)]*\**\s*"  # a small model decorates: "**SCENE 2:**", "1. SHOT", "- SHOT"
_SEC = r"\(?~?\s*(\d+(?:[.,]\d+)?)\s*s(?:ec\w*)?\.?\s*\)?"
_SCENE = re.compile(_LEAD + r"(new\s+)?scene\b\s*(?:after\s+(\d+)|#?(\d+)\b(?!\s*s(?:ec\w*)?\b))?[\s,\-–(]*(?:" + _SEC + r")?\s*\**\s*[:.|\-–—]?\s*\**\s*(.*)$", re.I)
_SHOT = re.compile(_LEAD + r"shot\b\s*(?:#?\d+\s*[,;:\-–(|]\s*|#?\d+\s+(?=[\d(]))?(?:" + _SEC + r")?\s*\**\s*[:|\-–—]?\s*\**\s*(.*)$", re.I)
_PERSON = re.compile(_LEAD + r"(?:person|people|character|thing|place)\b\s*\**\s*:\s*\**\s*(.+)$", re.I)
_AROUND = re.compile(_LEAD + r"(?:around|background)\b\s*\**\s*[:|]\s*\**\s*(.+)$", re.I)
_REMOVE = re.compile(_LEAD + r"(?:remove|delete|cut)\s+scene\s+#?(\d+)", re.I)
_TITLE = re.compile(_LEAD + r"title\b\s*\**\s*:\s*\**\s*(.+)$", re.I)
_THINK = re.compile(r"<think>.*?(?:</think>|$)", re.S | re.I)


def _clean(text: str) -> str:
    return re.sub(r"\*\*|__|`", "", text or "").strip().strip("*|").strip()


def _person(rest: str) -> dict | None:
    parts = [x.strip() for x in (rest.split("|") if "|" in rest else rest.split(",", 2))]
    name, what, look, voice = (parts + [""] * 4)[:4]
    return {"name": name[:60], "what": re.sub(r"^(a|an|the)\s+", "", what.lower())[:30], "look": look[:400], "voice": re.sub(r"^(none|n/a|-|no voice)$", "", voice, flags=re.I)[:200]} if name else None


def shot(rest: str, seconds: float | None) -> dict | None:
    """One line of a script as a shot: "close-up, push in | Paula looks up. | rain". Its camera may be missing, or be
    the first sentence of what happens."""
    parts = [_clean(x) for x in rest.split("|")]
    out: dict = {"size": "", "angle": "", "move": "", "into": "cut", "sound": ""}
    if len(parts) > 1:
        got, left = camera.read(parts[0])
        if got or not parts[0]:
            out |= got
            parts = parts[1:]
        elif len(parts) > 2:  # words of its own for the camera
            out["size"] = parts[0][:80]
            parts = parts[1:]
    text, *more = parts
    if not any(out[k] for k in ("size", "angle", "move")):
        got, text = camera.lead(text)
        out |= got
    if more:
        out["sound"] = re.sub(r"^(?:sounds?|audio|sfx)\s*:\s*", "", "; ".join(x for x in more if x and not re.fullmatch(r"(?i)none|n/a|-|silence\.?", x)), flags=re.I)[:300]
    elif m := re.search(r"\s*\b(?:Sounds?|Audio|SFX)\s*:\s*([^\"“«]+)$", text):
        out["sound"], text = m[1].strip().rstrip(".")[:300], text[:m.start()].strip()
    if not text:
        return None
    return {**out, "text": text, "seconds": script.half(max(seconds or script.estimate(text), script.spoken(text))), "fixed": False}


def _blank() -> dict:
    return {"place": "", "about": "", "around": "", "seconds": None, "shots": [], "at": None, "after": None}


def read(text: str) -> dict:
    """An answer: {title, people, scenes, removed}. A scene: {place, about, around, seconds, shots, at: its number (or None), after:
    the one a new one comes after}. A line that is none of these goes on with the one before."""
    out: dict = {"title": "", "people": [], "scenes": [], "removed": []}
    scenes = out["scenes"]
    for line in _THINK.sub("", text or "").splitlines():
        line = line.strip()
        if not line or set(line) <= set("-=*_|` "):
            continue
        if m := _REMOVE.match(line):
            out["removed"].append(int(m[1]))
        elif m := _SHOT.match(line):
            if not scenes:
                scenes.append(_blank())
            if s := shot(m[2], _number(m[1])):
                scenes[-1]["shots"].append(s)
        elif m := _AROUND.match(line):
            if not scenes:
                scenes.append(_blank())
            scenes[-1]["around"] = _clean(m[1])[:1000]
        elif m := _SCENE.match(line):
            place, about, around = ([x.strip() for x in _clean(m[5]).split("|", 2)] + ["", ""])[:3]
            scenes.append({"place": place[:500], "about": about[:2000], "around": around[:1000], "seconds": _number(m[4]), "shots": [],
                           "at": int(m[3]) if m[3] and not m[1] else None, "after": int(m[2]) if m[2] else None, "new": bool(m[1])})
        elif not scenes and (m := _TITLE.match(line)):
            out["title"] = _clean(m[1]).strip("\"“”")[:200]
        elif m := _PERSON.match(line):
            if p := _person(_clean(m[1])):
                out["people"].append(p)
        elif scenes and scenes[-1]["shots"] and (m := re.match(_LEAD + r"(?:sounds?|audio|sfx)\s*:\s*(.+)$", line, re.I)):
            scenes[-1]["shots"][-1]["sound"] = _clean(m[1]).rstrip(".")[:300]
        elif scenes and scenes[-1]["shots"]:
            last = scenes[-1]["shots"][-1]
            last["text"] = f"{last['text']} {_clean(line)}".strip()
        elif scenes:
            scenes[-1]["about"] = f"{scenes[-1]['about']} {_clean(line).lstrip('| ')}".strip()
    return out


def _number(x: str | None) -> float | None:
    return float(x.replace(",", ".")) if x else None


def fitting(s: dict, longest: float, most: int | None = None) -> list[dict]:
    """A scene as those that fit in one go: the language model may have written more than the video model can make. A
    little too long is made shorter instead (script.timed)."""
    seconds = sum(x["seconds"] or 0 for x in s["shots"])
    if seconds <= longest * 1.2 and (not most or len(s["shots"]) <= most):
        return [s]
    return [{**s, "about": s["about"] if k == 0 else "", "seconds": None, "shots": shots} for k, shots in enumerate(script.parted(s["shots"], longest, most))]


def findings(text: str, scenes: int) -> list[dict]:
    """What a review found: [{scene: its number or None, wrong, fix}]."""
    out = []
    for line in _THINK.sub("", text or "").splitlines():
        parts = [_clean(x) for x in line.split("|")]
        if len(parts) < 2:
            continue
        n = re.search(r"\d+", parts[0])
        at = int(n[0]) if n and 1 <= int(n[0]) <= scenes else None
        if parts[1]:
            out.append({"scene": at, "wrong": parts[1][:400], "fix": (parts[2] if len(parts) > 2 else "")[:400]})
    return out[:8]


def added(cast: list[dict], people: list[dict]) -> list[dict]:
    """The people of an answer who are not in the cast yet, as members without a picture."""
    have = {n.lower() for m in cast for n in script._names(m)}
    out = []
    for p in people:
        if p["name"].lower() not in have:
            have.add(p["name"].lower())
            out.append({"name": p["name"], "also": [], "what": p["what"], "look": p["look"], "voice": p.get("voice") or "", "picture": None})
    return out
