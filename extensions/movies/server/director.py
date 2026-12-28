"""What the language model that writes a movie is asked, and its answers read. It never sees more than it needs: first
it plans the movie (plan: its scenes, who is in them, what happens), then writes the shots of each scene on its own
(scene), several at a time when there is where to. So a long movie is many short answers, each shown as it comes, and a
small model does well enough. It can also change what is written (change), look it over for what is missing (review),
and make up a story (idea).

Its answers are plain lines that anybody could write by hand, and what it writes is a script like any other. The model
knows what a comedy is: it is told what kind of movie this is, and the craft of it (kinds/) in full only when it is a
small one, which forgets it otherwise (brief).

The instructions themselves are texts their user can change (words.py); here their holes are filled."""
from __future__ import annotations

import re

from . import camera, enforced, script, words
from .makers import Maker

SMALL = 20  # billions of parameters: a model with fewer gets the notes on the craft

# ---------------------------------------------------------------- what it is told of the movie


def _cast(movie: dict) -> str:
    cast = movie["cast"]
    named = [m for m in cast if (m.get("name") or "").strip()]
    if not named:
        return words.say(movie, words.CHOICES, "nobody")
    lines = []
    for m in named:
        also = f" (also called {', '.join(m['also'])})" if m.get("also") else ""
        about = ", ".join(x for x in ((m.get("what") or "").strip(), (m.get("look") or "").strip()) if x)
        lines.append(f"- {m['name']}{also}{': ' + about if about else ''}{' (has a picture)' if m.get('picture') is not None else ''}")
    return "The cast:\n" + "\n".join(lines)


def brief(movie: dict, maker: Maker, size: float | None = None) -> str:
    """The movie in a few lines: what kind it is, how it looks and feels, how fast it is, how much may be made up, and
    what the video model can do. size: the language model's, in billions of parameters (None: not known, a small one)."""
    b = movie.get("brief") or {}
    kind, style = words.of(words.KINDS, movie).get(b.get("kind") or ""), words.of(words.STYLES, movie).get(b.get("style") or "")
    help_, own = b.get("help") or "auto", b.get("kind") == "custom"
    notes = kind and kind.values["text"].strip() and (help_ == "full" or help_ == "auto" and (size or 0) < SMALL)
    pace = b.get("pace") or ""
    return words.say(movie, words.WRITER, "movie",
                     type=(b.get("kind_text") or "").strip() if own else kind.label if kind else "",
                     craft=kind.values["text"].strip() if notes else words.say(movie, words.CHOICES, "craft") if kind else "",
                     look=(b.get("style_text") or "").strip() if b.get("style") == "custom" else style.values["words"] if style else "",
                     after=(b.get("tone") or "").strip(), every=(movie.get("look") or "").strip(),
                     pace=(b.get("pace_text") or "").strip() if pace == "custom" else words.say(movie, words.CHOICES, f"pace.{pace}") if pace else "",
                     model=words.say(movie, words.MODELS, maker.id), least=f"{maker.least:g}", longest=f"{_longest(movie, maker):g}")


def _longest(movie: dict, maker: Maker) -> float:
    return min(movie.get("longest") or maker.best, maker.most)


def _choice(movie: dict, id: str, /, **holes) -> str:
    return words.say(movie, words.CHOICES, id, **holes)


def _speech(movie: dict) -> str:
    spoken = ((movie.get("brief") or {}).get("speech") or "").strip()
    shots = _choice(movie, "language.story" if movie.get("language") == "story" else "language.en")
    return " ".join(x for x in (shots, _choice(movie, "speech.said", language=spoken) if spoken else _choice(movie, "speech.story")) if x)


def _freedom(movie: dict) -> str:
    return _choice(movie, f"freedom.{(movie.get('brief') or {}).get('freedom') or 'fill'}")


def _camera(movie: dict) -> str:
    names = lambda terms: ", ".join(t.label.lower() for t in terms if t.id != "cut")  # noqa: E731
    return words.say(movie, words.WRITER, "camera", sizes=names(camera.SIZES), angles=names(camera.ANGLES), moves=names(camera.MOVES), begins=names(camera.BEGINS))


# ---------------------------------------------------------------- what is asked
def _told(movie: dict, maker: Maker, size: float | None, id: str, /, **holes) -> str:
    """One of the instructions, whole, and what is added whatever they say."""
    return words.say(movie, words.WRITER, id, movie=brief(movie, maker, size), cast=_cast(movie), language=_speech(movie), **holes) + f"\n\n{enforced.AUDIENCE}"


def plan(movie: dict, maker: Maker, size: float | None = None) -> str:
    long_ = (movie.get("brief") or {}).get("seconds")
    length = _choice(movie, "length.about", length=_time(long_), scenes=max(1, round(long_ / min(12, _longest(movie, maker))))) if long_ else _choice(movie, "length.free")
    return _told(movie, maker, size, "plan", length=length, freedom=_freedom(movie))


def scene(movie: dict, maker: Maker, size: float | None = None) -> str:
    shots = "exactly ONE shot" if maker.shots == 1 else f"at most {maker.shots} shots" if maker.shots else "as many shots as it needs"
    return _told(movie, maker, size, "shots", shots=shots, how=words.say(movie, words.WRITER, "how"), sound="" if maker.speaks else _choice(movie, "silent"),
                 freedom=_freedom(movie), camera=_camera(movie))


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
    return _told(movie, maker, size, "change", how=words.say(movie, words.WRITER, "how"), camera=_camera(movie))


def review(movie: dict, maker: Maker, size: float | None = None) -> str:
    return _told(movie, maker, size, "review")


def idea(movie: dict, maker: Maker, size: float | None = None) -> str:
    long_ = (movie.get("brief") or {}).get("seconds") or 40
    return _told(movie, maker, size, "idea", length=_time(long_), words=max(90, min(400, int(long_ * 3))))


def idea_asked(movie: dict) -> str:
    story = (movie.get("story") or "").strip()
    if story:
        return _choice(movie, "improve", story=story)
    language = ((movie.get("brief") or {}).get("speech") or "").strip()
    return _choice(movie, "surprise") + (f" Write it in {language}." if language else "")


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
