"""A movie's script: who is in a scene, how long things take, and what a name stands for. Nothing here knows of the
database, the queue or a model: how each video model is told a scene is its maker's (makers/).

    cast    [{"name": "Paula", "also": ["the waitress"], "what": "woman", "picture": 12, "box": [0.1, 0, 0.4, 1], "look": "...", "voice": "..."}]
    scene   {"place": "A small cafe at dusk", "about": "Paula sees George for the first time.", "around": "People talk at the other tables.", "shots": [
                {"text": "Paula looks at George.", "size": "close", "angle": "", "move": "push_in", "into": "cut", "sound": "rain", "seconds": 4, "fixed": false}]}

The script is written with names. A Reading is a scene as a model is to read it: each name outside quotes becomes what
it stands for ("the woman in picture 1", or how somebody without a picture looks), and only the pictures of who is
there go with it, numbered from 1. box: the part of the picture that is them, when somebody else is in it too. told()
says it in plain sentences, with the time of each cut."""
from __future__ import annotations

import re
from collections.abc import Callable

from . import camera, sense, words

MIN, MAX = 5.0, 15.0      # what the model was made for, in seconds: a scene is no shorter, and no longer unless the movie says (longest)
MOST = 60.0               # what a movie may say
SHORTEST = 1.0            # a shot's
STEP = 0.5                # lengths are in half seconds
CLOSE = {"close", "extreme_close", "insert", "pov"}  # frames with room for one thing
GONE = re.compile(r"\b(?:leaves?|left|exits?|walks? (?:away|off|out)|goes (?:away|off|out)|runs? (?:away|off|out)|disappears?|drives? (?:away|off)|se va|sale)\b", re.I)
SPEECH = 2.4              # words said in a second
_QUOTED = re.compile(r'("[^"]*"|“[^”]*”|«[^»]*»)')
_NUMBERS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
            "un": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6, "siete": 7, "ocho": 8, "nueve": 9, "diez": 10}


# ---------------------------------------------------------------- the cast
PLACES = re.compile(r"""\b(?:place|room|\w+room|street|road|cafe|café|restaurant|bar|house|home|building|hall|hallway|corridor|school|office|shop|store|market|kitchen|garden|park|yard|
    square|city|town|village|beach|forest|woods|mountain|hill|lake|river|sea|landscape|field|station|church|hospital|hotel|bridge|stairs|roof|cellar|attic|garage|studio|stage|background|
    lugar|calle|casa|escuela|pasillo|oficina|cocina|jardín|parque|plaza|playa|bosque)\b""", re.I | re.X)


# a place that only points at the scene before: "Same place and time", "El mismo lugar", "As before"
_BACK = re.compile(r"\b(same|ditto|idem|ídem|unchanged|mism[oa]s?|igual|mesm[oa]s?|même|stess[oa]|gleiche[rn]?|derselbe|dieselbe|dasselbe)\b|\bas (before|above)\b", re.I)
_EMPTY = set("""the a an and as at in of to that this it is still again before above previous last earlier scene place location
    setting spot time moment hour day el la los las un una y e en de del que como aún todavía antes anterior escena lugar sitio
    hora momento tiempo día le les et au du lieu endroit heure temps scène précédente o os as no na lugar mesmo tempo cena
    il lo luogo posto ora scena der die das und ort zeit szene wie zuvor continues continued continúa sigue""".split())


def places(told: list[str]) -> list[str]:
    """Each scene's place, said in full. A scene is made alone: the video model never sees the scene before it, so
    "Same place and time" tells it nothing, and no picture of the place is found for it. A place that only points
    back takes the place of the scene before. One that adds something ("The same cafe, an hour later") is left."""
    out: list[str] = []
    for p in told:
        p = (p or "").strip()
        points = bool(_BACK.search(p)) and not [w for w in re.findall(r"[^\W\d_]+", _BACK.sub(" ", p).lower()) if w not in _EMPTY]
        out.append(out[-1] if points and out and out[-1] else p)
    return out


THINGS = re.compile(r"\b(?:thing|object|car|bicycle|bike|letter|ring|bag|book|phone|objeto|cosa|coche|carta|anillo)\b", re.I)


def kind_of(member: dict) -> str:
    """What a member is: "person" (somebody of the cast, an animal too), "place" or "thing". Said with it (its list in
    the movie's page); for a movie written before they were told apart, by the word for what it is."""
    said, what = member.get("kind") or "", member.get("what") or ""
    return said if said in ("person", "place", "thing") else "place" if PLACES.search(what) else "thing" if THINGS.search(what) else "person"


def alone(member: dict) -> bool:
    """Whether somebody is cut out of their picture, so what is behind them there does not come into the scene. A place is
    its whole picture. cut: said by hand, "yes" or "no"."""
    said = member.get("cut") or ""
    return said == "yes" or said != "no" and kind_of(member) != "place"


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


def spoken(text: str) -> float:
    """The least a shot takes for what is said in it to be said."""
    said = sum(len(re.findall(r"\w+", q)) for q in _QUOTED.findall(text))
    return half(said / SPEECH + 0.5) if said else 0.0


def timed(shots: list[dict], longest: float = MAX, least: float = MIN) -> list[float]:
    """The shots' lengths as the scene is made: those typed as they are, the others stretched or shortened when the
    scene would be shorter or longer than the model makes. A scene too long all the same is left so (problem says it)."""
    each = [float(s.get("seconds") or estimate(s.get("text", ""))) for s in shots]
    total, free = sum(each), [i for i, s in enumerate(shots) if not s.get("fixed")]
    want = min(longest, max(least, total))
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


def length(scene: dict, longest: float = MAX, least: float = MIN) -> float:
    """A scene's, as it is asked of the model."""
    return max(least, sum(timed(scene["shots"], longest, least))) if scene["shots"] else least


def parted(shots: list[dict], longest: float = MAX, most: int | None = None) -> list[list[dict]]:
    """A scene's shots as the fewest scenes that each fit in one go, cut between shots. most: the shots one can have."""
    out: list[list[dict]] = [[]]
    for s, sec in zip(shots, [float(s.get("seconds") or estimate(s.get("text", ""))) for s in shots]):
        now = sum(float(x.get("seconds") or estimate(x.get("text", ""))) for x in out[-1])
        if out[-1] and (now + sec > longest or most and len(out[-1]) >= most):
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


def pictures_of(movie: dict, scene: dict) -> tuple[list[int], list[tuple]]:
    """Who is in a scene (their places in the cast), and what is seen of them, each once, in the cast's order."""
    cast = movie["cast"]
    there = who(cast, movie.get("look") or "", scene.get("place") or "", scene.get("around") or "", *(s["text"] for s in scene["shots"]))
    return there, list(dict.fromkeys(x for i in there if (x := _seen(cast[i]))))


class Reading:
    """A scene for a model to read. refs: the model is given the pictures of who is there, so a name is a picture; else
    a name is how they look."""

    def __init__(self, movie: dict, scene: dict, refs: bool = True):
        self.movie, self.scene, self.cast, self.shots = movie, scene, movie["cast"], scene["shots"]
        self.there, seen = pictures_of(movie, scene)
        self.pictures = seen if refs else []
        self.number = {i: self.pictures.index(x) + 1 if refs and (x := _seen(self.cast[i])) else None for i in self.there}
        self.find, self.whose = _finder(self.cast)

    def alone(self) -> list[int]:
        """Which of the pictures (from 0) are of somebody to be cut out of them. One that shows a place too stays whole."""
        shows = [[i for i in self.there if self.number.get(i) == n] for n in range(1, len(self.pictures) + 1)]
        return [k for k, who_ in enumerate(shows) if who_ and all(alone(self.cast[i]) for i in who_)]

    def stands_for(self, i: int) -> str:
        return _stands_for(self.cast[i], self.number.get(i))

    def named(self, text: str, stands: Callable[[int], str] | None = None) -> str:
        """A text with what each name stands for. What is said aloud is said as written."""
        if self.find is None:
            return text
        stands = stands or self.stands_for
        pieces = _QUOTED.split(text)
        pieces[::2] = [self.find.sub(lambda m: stands(self.whose[m[1]]), p) for p in pieces[::2]]
        # a sentence starts with a capital, whoever it starts with
        pieces[::2] = [_capital(p) if k == 0 else re.sub(r"([.!?]\s+)([a-z])", lambda m: m[1] + m[2].upper(), p) for k, p in enumerate(pieces[::2])]
        return "".join(pieces)

    def every_scene(self) -> list[str]:
        """What is true of every scene: what the movie's type and look say, and its writer."""
        return [x for x in (kind_says(self.movie), self.movie.get("look") or "", sense.rules(self.movie)) if x.strip()]

    def where(self) -> str:
        """The place with what goes on in it, as it is said again after each cut: a shot that does not say where it is
        can be anywhere, such as where somebody's picture was taken."""
        place, around = (self.scene.get(k) or "" for k in ("place", "around"))
        return " ".join(x.strip().rstrip(".") + "." for x in (place, around) if x.strip())

    def still(self, k: int) -> list[int]:
        """Who was seen in the scene before its shot k (from 0) and is there yet, though the shot does not name them: a
        model forgets them at a cut. Not where the frame has no room for them, and not who left."""
        if (self.shots[k].get("size") or "") in CLOSE:
            return []
        last: dict[int, str] = {}
        for s in self.shots[:k]:
            for i in who(self.cast, s["text"]):
                last[i] = s["text"]
        now = who(self.cast, self.scene.get("place") or "", self.scene.get("around") or "", self.shots[k]["text"])
        return [i for i, text in sorted(last.items()) if i not in now and alone(self.cast[i]) and not GONE.search(" ".join(_QUOTED.split(text)[::2]))]

    def remain(self, k: int, stands: Callable[[int], str]) -> str:
        """"The man and the woman are still there, where they were."""
        there = [stands(i) for i in self.still(k)]
        return _sentence(words.say(self.movie, words.SAID, "still.more" if len(there) > 1 else "still.one", who=" and ".join(there))) if there else ""

    def happens(self, shot: dict) -> str:
        """A shot's text, with what its gestures are."""
        more = sense.gestures(self.movie, shot["text"])
        return f"{_sentence(shot['text'])} {more}" if more else shot["text"]

    def times(self) -> list[float]:
        """When each shot begins."""
        out, at = [], 0.0
        for sec in timed(self.shots, self.movie.get("longest") or MAX, self.movie.get("least") or MIN):
            out.append(at)
            at += sec
        return out

    def voiced(self, text: str, heard: set[int]) -> str:
        """A shot's text with the voice of whoever speaks said right where the line is, once a scene (heard: whose was).
        Never apart from a line: a model told of a voice with nothing to say makes the words up."""
        pieces, said, last = _QUOTED.split(text), sense.lines(text), None
        for k in range(0, len(pieces), 2):
            for m in self.find.finditer(pieces[k]) if self.find else ():
                last = self.whose[m[1]]
            if k + 1 >= len(pieces) or k // 2 not in said:
                continue
            i, after = last, pieces[k + 2]
            by = self.find.search(after) if i is None and self.find else None  # "Go," says Paula.
            if by:
                i = self.whose[by[1]]
            if i is None or i in heard or not self.voice(i):
                continue
            heard.add(i)
            if by:
                pieces[k + 2] = f"{after[:by.end()]}, {self.spoken(i)}{after[by.end():]}"
            else:
                pieces[k] = led(pieces[k], self.spoken(i))
        return "".join(pieces).lstrip()

    def spoken(self, i: int) -> str:
        """"in a low, hoarse voice"."""
        return words.say(self.movie, words.SAID, "voice.before", voice=self.voice(i))

    def voice(self, i: int) -> str:
        """"a low, hoarse voice", or nothing."""
        v = (self.cast[i].get("voice") or "").strip().rstrip(".")
        return (v if re.match(r"(a|an|the)\b", v) else _article(v)) if v else ""


def _capital(text: str) -> str:
    return re.sub(r"(^|[.!?]\s+)([a-z])", lambda m: m[1] + m[2].upper(), text)


def led(before: str, how: str) -> str:
    """What leads to a line, with how it is said: "Paula says, in a low voice: "."""
    before = before.rstrip()
    open_ = before.rstrip(":, ")
    if not how:
        return before + " "
    return f"{before} {how[:1].upper()}{how[1:]}: " if not open_ or open_[-1] in ".!?" else f"{open_}, {how}: "


def framed(movie: dict, shot: dict) -> str:
    """How a shot is seen, as part of a sentence: "a close-up from a low angle"."""
    size, angle = camera.said(movie, "size", shot.get("size") or ""), camera.said(movie, "angle", shot.get("angle") or "")
    return " ".join(x for x in (size or ("a shot" if angle else ""), angle) if x)


def kind_says(movie: dict) -> str:
    """What the movie's type and look say in every scene."""
    b = movie.get("brief") or {}
    kind, style = words.of(words.KINDS, movie).get(b.get("kind") or ""), words.of(words.STYLES, movie).get(b.get("style") or "")
    look = b.get("style_text") or "" if b.get("style") == "custom" else style.values["words"] if style else ""
    return " ".join(x.strip() for x in (kind.values["words"] if kind else "", look) if x.strip())


def spelled(r: Reading, form: str, stands: Callable[[], Callable[[int], str]], speaks: bool = True, cuts: bool = True, **more: str) -> str:
    """A scene in sentences, as a form of words.FORMS lays them out (plain, prose). stands: what a name stands for, begun
    anew for each shot. cuts: the model makes several shots. more: what else the form has room for."""
    say = lambda id, **holes: words.say(r.movie, words.FORMS, f"{form}.{id}", **holes)  # noqa: E731
    shots, heard = [], set()
    for k, (s, at) in enumerate(zip(r.shots, r.times())):
        who_, frame = stands(), framed(r.movie, s)
        what = r.voiced(r.happens(s), heard) if speaks else unspoken(r.happens(s))
        sound = words.say(r.movie, words.SAID, "sound", sound=r.named(s["sound"].strip(), who_)) if speaks and (s.get("sound") or "").strip() else ""
        holes = {"what": _sentence(r.named(what, who_)), "move": _sentence(camera.said(r.movie, "move", s.get("move") or "")), "sound": _sentence(sound)}
        if k and cuts:
            shots.append(_sentence(say("next", time=_at(at), cut=camera.said(r.movie, "into", s.get("into") or "cut"), frame=frame or words.say(r.movie, words.SAID, "frame.other"),
                                       place=r.named(r.where(), who_), still=r.remain(k, who_), **holes)))
        else:
            shots.append(say("first", frame=_sentence(frame), **holes))
    return say("scene", every=" ".join(_sentence(r.named(x)) for x in r.every_scene()), place=r.named(r.where()), shots=" ".join(x for x in shots if x),
               voices=sense.heard(r.movie, r.shots) if speaks else "", **more)


_SAYS = r"(?:says|asks|replies|answers|whispers|shouts|yells|adds|cries|murmurs|screams|sings)"
_QUOTE = r"(?:\"[^\"]*\"|“[^”]*”|«[^»]*»)"
_WRITTEN = r"\b(?:sign|label|caption|screen|title|letter|note|headline|banner|poster|written|reads|text)\b"


def unspoken(text: str) -> str:
    """A shot without what is said in it, for a model that makes no sound: "Paula says: "Go."" is Paula talking. What is
    written on a sign stays."""
    text = re.sub(rf"{_QUOTE}\s*,?\s*{_SAYS}\s+([^.,;:!?\"“«]+)", r"\1 talks", text)
    text = re.sub(rf"\b{_SAYS}\b[^\"“«.]{{0,40}}[:,]?\s*{_QUOTE}\.?", "talks.", text)
    pieces = re.split(rf"({_QUOTE})", text)
    pieces[1::2] = [q if re.search(_WRITTEN + r"[^.\"“«]*$", pieces[2 * k], re.I) else "" for k, q in enumerate(pieces[1::2])]
    return re.sub(r"\s+([.,!?])", r"\1", re.sub(r"\s{2,}", " ", "".join(pieces))).strip(" ,")


def told(movie: dict, scene: dict, refs: bool = True) -> tuple[str, list[tuple]]:
    """A scene in plain sentences, and what it is made from: (picture, the part of it or None) of who is there, in the
    order they are numbered."""
    r = Reading(movie, scene, refs)
    return spelled(r, "plain", lambda: r.stands_for, music="" if movie.get("music") else words.say(movie, words.SAID, "music.off")), r.pictures


def _article(voice: str) -> str:
    voice = voice if "voice" in voice.lower() else f"{voice} voice"
    return ("an " if voice[0].lower() in "aeiou" else "a ") + voice
