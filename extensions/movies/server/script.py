"""A movie's script, and what a video model is given of it. Nothing here knows of the database, the queue or a model.

    cast    [{"name": "Paula", "also": ["the waitress"], "what": "woman", "picture": 12, "box": [0.1, 0, 0.4, 1], "look": "...", "voice": "..."}]
    scene   {"place": "A small cafe at dusk", "shots": [{"text": "Paula looks at George.", "seconds": 4, "fixed": false}]}

The script is written with names. told() is a scene as the model reads it: each name outside quotes becomes what it
stands for ("the woman in picture 1", or how somebody without a picture looks, the same words every time), only the
pictures of who is there go with it, numbered from 1, and each cut has its time. box: the part of the picture that is
them, when somebody else is in it too."""
from __future__ import annotations

import re

MIN, MAX = 5.0, 15.0      # what the model was made for, in seconds: a scene is no shorter, and no longer unless the movie says (longest)
MOST = 60.0               # what a movie may say
SHORTEST = 1.0            # a shot's
STEP = 0.5                # lengths are in half seconds
QUIET = "No background music."
SPEECH = 2.4              # words said in a second
_QUOTED = re.compile(r'("[^"]*"|“[^”]*”|«[^»]*»)')
_NUMBERS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
            "un": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6, "siete": 7, "ocho": 8, "nueve": 9, "diez": 10}


# ---------------------------------------------------------------- the cast
def _names(member: dict) -> list[str]:
    return [n for n in (member.get("name", "").strip(), *(a.strip() for a in member.get("also") or [])) if n]


def _finder(cast: list[dict]) -> tuple[re.Pattern | None, dict[str, int]]:
    """What finds any name of the cast in a text, the longest first ("Paula's mother" before "Paula"), and whose it is.
    Names are found as they are written, capitals too: Rose is not a rose."""
    whose: dict[str, int] = {}
    for i, m in enumerate(cast):
        for n in _names(m):
            whose.setdefault(n, i)
            if n[0].islower():  # "the waitress" starts a sentence too
                whose.setdefault(n[0].upper() + n[1:], i)
    if not whose:
        return None, whose
    longest = sorted(whose, key=len, reverse=True)
    return re.compile(r"(?<![\w])(" + "|".join(re.escape(n) for n in longest) + r")(?![\w])"), whose


def who(cast: list[dict], *texts: str) -> list[int]:
    """Who is in these texts (their places in the cast), in the cast's order. Somebody only talked about, within
    quotes, is not there."""
    find, whose = _finder(cast)
    if find is None:
        return []
    return sorted({whose[m[1]] for t in texts for piece in _QUOTED.split(t)[::2] for m in find.finditer(piece)})


def _stands_for(member: dict, picture: int | None) -> str:
    """What the model reads for a name."""
    what, look = (member.get("what") or "").strip(), (member.get("look") or "").strip().rstrip(".")
    if picture is not None:
        return f"the {what} in picture {picture}" if what else f"picture {picture}"
    if not look:
        return f"the {what}" if what else member["name"].strip()
    if not what or re.search(rf"\b{re.escape(what)}\b", look, re.I):  # "a tall man in a grey suit"
        return look
    return f"the {what} {look}" if re.match(r"(with|in|wearing|who|dressed)\b", look, re.I) else f"the {what} ({look[0].lower() + look[1:]})"


# ---------------------------------------------------------------- lengths
def estimate(text: str) -> float:
    """How long a shot takes, from its words: what is said in it, how much happens, and what it says of time itself
    ("for a few seconds", "3 seconds"). Half seconds."""
    said = sum(len(re.findall(r"\w+", q)) for q in _QUOTED.findall(text))
    plain = " ".join(_QUOTED.split(text)[::2])
    low = plain.lower()
    if m := re.search(r"\b(\d+(?:[.,]\d+)?|" + "|".join(_NUMBERS) + r")\s*(?:-\s*)?(?:seconds?|secs?|segundos?)\b", low):
        told = _NUMBERS.get(m[1]) or float(m[1].replace(",", "."))
        return half(max(told, said / SPEECH + 0.5 if said else 0))
    if re.search(r"\b(a few|some|several|unos|algunos)\s+(seconds|segundos)\b", low):
        base = 3.5
    else:
        base = 2.0 + min(3.0, 0.1 * len(re.findall(r"\w+", plain)))
        base += 1.0 * len(re.findall(r"\b(slowly|lentamente|pause|pausa|a moment|un momento)\b", low))
    return half(max(base, said / SPEECH + 1.0 if said else 0))


def half(x: float) -> float:
    return max(SHORTEST, round(x / STEP) * STEP)


def timed(shots: list[dict], longest: float = MAX) -> list[float]:
    """The shots' lengths as the scene is made: those typed as they are, the others stretched or shortened when the
    scene would be shorter or longer than the model makes. A scene too long all the same is left so (problem says it)."""
    each = [float(s.get("seconds") or estimate(s.get("text", ""))) for s in shots]
    total, free = sum(each), [i for i, s in enumerate(shots) if not s.get("fixed")]
    want = min(longest, max(MIN, total))
    if not free or total == want:
        return each
    typed, theirs = sum(x for i, x in enumerate(each) if i not in free), sum(each[i] for i in free)
    room = max(SHORTEST * len(free), want - typed)
    for i in free:
        each[i] = max(SHORTEST, int(each[i] * room / theirs / STEP) * STEP)
    # what rounding left goes to the longest, half a second at a time
    while sum(each) < want - 1e-9:
        each[max(free, key=lambda i: each[i] if want > total else -each[i])] += STEP
    return each


def length(scene: dict, longest: float = MAX) -> float:
    """A scene's, as it is asked of the model."""
    return max(MIN, sum(timed(scene["shots"], longest))) if scene["shots"] else MIN


def parted(shots: list[dict], longest: float = MAX) -> list[list[dict]]:
    """A scene's shots as the fewest scenes that each fit in one go, cut between shots."""
    out: list[list[dict]] = [[]]
    for s, sec in zip(shots, [float(s.get("seconds") or estimate(s.get("text", ""))) for s in shots]):
        now = sum(float(x.get("seconds") or estimate(x.get("text", ""))) for x in out[-1])
        if out[-1] and now + sec > longest:
            out.append([])
        out[-1].append(s)
    return out


# ---------------------------------------------------------------- what the model reads
def _at(seconds: float) -> str:
    return f"{seconds:g} second{'' if seconds == 1 else 's'}"


def _sentence(text: str) -> str:
    text = text.strip()
    text = text[:1].upper() + text[1:]
    return text if not text or text[-1] in ".!?\"”»" else text + "."


def _seen(member: dict) -> tuple | None:
    """What is seen of somebody: their picture, and the part of it that is them (None: all of it)."""
    return (member["picture"], tuple(member["box"]) if member.get("box") else None) if member.get("picture") is not None else None


def told(movie: dict, scene: dict) -> tuple[str, list[tuple]]:
    """A scene as the model reads it, and what it is made from: (picture, the part of it or None) of who is there, in
    the order they are numbered."""
    cast = movie["cast"]
    texts = [scene.get("place") or "", *(s["text"] for s in scene["shots"])]
    there = who(cast, movie.get("look") or "", *texts)
    pictures = list(dict.fromkeys(x for i in there if (x := _seen(cast[i]))))
    find, whose = _finder(cast)
    number = {i: pictures.index(x) + 1 if (x := _seen(cast[i])) else None for i in there}

    def named(text: str) -> str:
        if find is None:
            return text
        pieces = _QUOTED.split(text)  # what is said is said as written
        pieces[::2] = [find.sub(lambda m: _stands_for(cast[whose[m[1]]], number.get(whose[m[1]])), p) for p in pieces[::2]]
        # a sentence starts with a capital, whoever it starts with
        return re.sub(r"(^|[.!?]\s+)([a-z])", lambda m: m[1] + m[2].upper(), "".join(pieces))

    lines = [_sentence(named(x)) for x in (movie.get("look") or "", scene.get("place") or "") if x.strip()]
    at = 0.0
    for s, sec in zip(scene["shots"], timed(scene["shots"], movie.get("longest") or MAX)):
        words = _sentence(named(s["text"]))
        lines.append(words if at == 0 else f"At {_at(at)} the camera cuts to another shot. {words}")
        at += sec
    # a voice, for whoever speaks: the one named last before the quote
    for i in _speakers(cast, find, whose, scene["shots"]):
        if voice := (cast[i].get("voice") or "").strip().rstrip("."):
            lines.append(_sentence(f"{_stands_for(cast[i], number.get(i))} speaks with {voice if re.match(r'(a|an|the)\b', voice) else _article(voice)}"))
    if not movie.get("music"):
        lines.append(QUIET)
    return " ".join(lines), pictures


def _article(voice: str) -> str:
    voice = voice if "voice" in voice.lower() else f"{voice} voice"
    return ("an " if voice[0].lower() in "aeiou" else "a ") + voice


def _speakers(cast: list[dict], find: re.Pattern | None, whose: dict[str, int], shots: list[dict]) -> list[int]:
    out: list[int] = []
    for s in shots if find else []:
        last = None
        pieces = _QUOTED.split(s["text"])
        for k, p in enumerate(pieces):
            if k % 2:
                after = next(iter(find.finditer(pieces[k + 1])), None) if k + 1 < len(pieces) else None
                speaker = last if last is not None else whose[after[1]] if after else None  # "Go," says Paula.
                if speaker is not None and speaker not in out:
                    out.append(speaker)
            else:
                for m in find.finditer(p):
                    last = whose[m[1]]
    return out


# ---------------------------------------------------------------- what is wrong with it
def problem(movie: dict, scene: dict, at: int, most: int) -> str | None:
    """Why a scene cannot be made, said for who wrote it. None: it can."""
    if not any(s["text"].strip() for s in scene["shots"]):
        return f"Scene {at} is empty."
    longest = movie.get("longest") or MAX
    seconds = sum(timed(scene["shots"], longest))
    if seconds > longest:
        return f"Scene {at} lasts {seconds:g} seconds. A scene of this movie can last {longest:g}."
    pictures = told(movie, scene)[1]
    if not pictures:
        return f"Scene {at} names nobody with a picture. Name somebody or some place of the cast that has one."
    if len(pictures) > most:
        return f"Scene {at} has {len(pictures)} people and places with a picture. A scene can have {most}."
    return None
