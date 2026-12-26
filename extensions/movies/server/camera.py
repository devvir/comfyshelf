"""What a shot can be, for people who never held a camera: how much is seen (size), from where (angle), how the camera
moves (move) and how the shot begins (into). Each has a plain sentence for whoever chooses it, the words a script says
for it, and what the video models are told (makers/). "" is the model's choice; what is none of these is said as written."""
from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Term:
    id: str
    label: str          # in the list, and in a script
    tip: str            # what it looks like, for whoever chooses
    says: str           # in a sentence for a video model: "a close-up", "the camera slowly pushes in"
    h3: str = ""        # MiniMax H3's own name for a move
    also: str = ""      # other names a script may use for it (a pattern)


SIZES = (
    Term("extreme_wide", "Extreme wide shot", "The place, with people tiny in it.", "an extreme wide shot", also=r"very wide shot|extreme long shot|aerial shot|establishing shot"),
    Term("wide", "Wide shot", "Everybody from head to foot, and the place around them.", "a wide shot", also=r"long shot|full shot|wide angle"),
    Term("medium", "Medium shot", "Somebody from the waist up.", "a medium shot", also=r"mid shot|medium two[- ]shot"),
    Term("two", "Two-shot", "Two people together in the frame.", "a two-shot", also=r"two shot"),
    Term("medium_close", "Medium close-up", "Somebody from the chest up.", "a medium close-up", also=r"medium close up"),
    Term("close", "Close-up", "A face fills the frame.", "a close-up", also=r"close up|closeup|tight shot"),
    Term("extreme_close", "Extreme close-up", "One detail of a face: the eyes, the mouth.", "an extreme close-up", also=r"extreme close up|macro shot|macro"),
    Term("insert", "Detail", "A thing or a hand, close.", "a close insert shot", also=r"insert shot|insert|detail shot"),
    Term("over_shoulder", "Over the shoulder", "One person seen from behind another.", "an over-the-shoulder shot", also=r"over[- ]the[- ]shoulder(?: shot)?|ots"),
    Term("pov", "Point of view", "What somebody sees, through their eyes.", "a point-of-view shot", also=r"pov(?: shot)?|point[- ]of[- ]view(?: shot)?|first[- ]person"),
)
ANGLES = (
    Term("eye", "Eye level", "As tall as the person.", "at eye level", also=r"eye[- ]level"),
    Term("low", "Low angle", "From below: it makes somebody look powerful.", "from a low angle", also=r"from below"),
    Term("high", "High angle", "From above: it makes somebody look small.", "from a high angle", also=r"from above"),
    Term("overhead", "Overhead", "Straight down, like a map.", "from directly overhead", also=r"top[- ]down|bird'?s[- ]eye(?: view)?"),
    Term("tilted", "Tilted", "Leaning to one side: something is wrong.", "with a tilted frame", also=r"dutch angle|canted"),
    Term("behind", "From behind", "Behind somebody, seeing where they go.", "from behind", also=r"rear view"),
    Term("side", "From the side", "Somebody in profile.", "from the side", also=r"profile|side view"),
)
MOVES = (
    Term("still", "Still", "The camera does not move.", "the camera stays still", "Static Shot", r"static(?: shot)?|still camera|locked[- ]off|fixed"),
    Term("push_in", "Push in", "Slowly closer: something matters.", "the camera slowly pushes in", "Push In", r"(?:slow(?:ly)? )?(?:push(?:es)?[- ]in|dolly[- ]in|moves closer)"),
    Term("pull_out", "Pull out", "Slowly away: we see where they are, or leave them.", "the camera slowly pulls back", "Pull Out", r"(?:slow(?:ly)? )?(?:pull(?:s)?[- ](?:out|back)|dolly[- ]out)"),
    Term("zoom_in", "Quick zoom in", "Suddenly closer: a surprise or a joke.", "the camera quickly zooms in", "Zoom In", r"(?:quick |crash |fast )?zoom(?:s)?[- ]in"),
    Term("zoom_out", "Zoom out", "The view opens from one place.", "the camera zooms out", "Zoom Out", r"zoom(?:s)?[- ]out"),
    Term("pan_left", "Pan left", "The camera turns its head to the left.", "the camera pans left", "Pan Left", r"pans? (?:to the )?left"),
    Term("pan_right", "Pan right", "The camera turns its head to the right.", "the camera pans right", "Pan Right", r"pans? (?:to the )?right|(?:slow )?(?<!whip )(?<!whip-)(?<!swish )pan(?!s? (?:to the )?left)"),
    Term("tilt_up", "Tilt up", "The camera looks up.", "the camera tilts up", "Tilt Up", r"tilts? up"),
    Term("tilt_down", "Tilt down", "The camera looks down.", "the camera tilts down", "Tilt Down", r"tilts? down"),
    Term("follow", "Follow", "The camera goes along with somebody.", "the camera follows the movement", "Tracking Shot", r"track(?:ing|s)?(?: shot)?|follow(?:ing|s)?(?: shot)?"),
    Term("slide", "Slide sideways", "The camera glides past things.", "the camera slides sideways", "Truck Right", r"truck(?:s|ing)?(?: left| right)?|slid(?:e|es|ing)(?: sideways)?|lateral(?: move)?"),
    Term("rise", "Rise", "The camera goes up and shows more.", "the camera rises", "Pedestal Up", r"cranes? up|rises?|pedestal up|boom up"),
    Term("sink", "Go down", "The camera comes down to somebody.", "the camera moves down", "Pedestal Down", r"cranes? down|lowers|pedestal down"),
    Term("circle", "Circle", "Around somebody: a big moment.", "the camera slowly circles around them", "Arc Shot", r"arcs?(?: shot| around)?|circl(?:e|es|ing)(?: around)?|orbit(?:s|ing)?"),
    Term("handheld", "Handheld", "A little shaky, as if somebody held it.", "the camera is handheld and slightly shaky", "Shake Slightly", r"hand[- ]?held|shaky(?: camera)?"),
    Term("whip", "Whip pan", "A very fast turn to something else.", "the camera whips around", "Pan Right with large amplitude at fast speed", r"whip[- ]pan|swish pan"),
)
BEGINS = (
    Term("cut", "Cut", "Straight to the next shot.", "the camera cuts to", "the camera cuts to"),
    Term("dissolve", "Dissolve", "One picture melts into the next: time passes.", "the image dissolves into", "the shot dissolves to", r"dissolves?|cross[- ]?fade"),
    Term("fade", "Fade from black", "Out of the dark: a new part begins.", "the image fades to black, then fades in on", "the shot fades to black, then fades in on", r"fades?(?: (?:in|from black))?"),
    Term("jump", "Jump cut", "The same frame a moment later.", "a jump cut to", "the camera jump-cuts to", r"jump[- ]cut"),
    Term("match", "Match cut", "To something with the same shape or movement.", "a match cut on the shape and movement to", "the camera match-cuts on the same shape and movement to", r"match[- ]cut"),
)
FIELDS = {"size": SIZES, "angle": ANGLES, "move": MOVES, "into": BEGINS}
_BY = {k: {t.id: t for t in terms} for k, terms in FIELDS.items()}


def term(field: str, value: str) -> Term | None:
    """The one of a list a shot has. None: nothing said, or words of its own (Custom)."""
    return _BY[field].get(value or "")


def said(movie: dict, field: str, value: str, h3: bool = False) -> str:
    """How it is said in a sentence: the term's words (its user may have changed them: words.CAMERA), or its writer's own.
    h3: by MiniMax H3's own name for it, where it has one."""
    if not term(field, value):
        return (value or "").strip().rstrip(".")
    from . import words
    e = words.of(words.CAMERA, movie)[f"{field}.{value}"].values
    return ((h3 and e["h3"].strip()) or e["says"]).strip()


def label(shot: dict) -> str:
    """A shot's camera as a script says it: "Close-up, low angle, push in"."""
    out = [(t.label if (t := term(k, shot.get(k) or "")) else (shot.get(k) or "").strip()) for k in ("size", "angle", "move") if shot.get(k)]
    if shot.get("into") and shot["into"] != "cut":
        out.append(t.label if (t := term("into", shot["into"])) else shot["into"])
    return ", ".join([x if i == 0 else x[:1].lower() + x[1:] for i, x in enumerate(out)])


def _finds(t: Term) -> re.Pattern:
    return re.compile(r"\b(?:" + "|".join(x for x in (re.escape(t.label.lower()), t.also) if x) + r")\b", re.I)


_FIND = {k: sorted(((t, _finds(t)) for t in terms if t.id != "cut"), key=lambda x: -len(x[0].label)) for k, terms in FIELDS.items()}
_FILLER = re.compile(r"\b(?:a|an|the|of|on|with|then|and|camera|shot|slow|slowly|slight|quick|gentle|gently|angle|view|at|from|to|in|move|moves|movement|cut)\b", re.I)


def read(text: str) -> tuple[dict, str]:
    """The camera words of a text, each in its field, and what is left of it without them."""
    out, left = {}, text
    for field in ("into", "angle", "size", "move"):
        for t, find in _FIND[field]:
            if m := find.search(left):
                out[field] = t.id
                left = left[:m.start()] + " " + left[m.end():]
                break
    return out, left


def lead(text: str) -> tuple[dict, str]:
    """A shot written as one text: its first sentence, when it is only camera words ("Wide shot, slow push in."), as
    fields, and the rest. "Close-up of Paula. She smiles." stays as it is written but for its size."""
    m = re.match(r"\s*([^.:|\"“«]{2,80}?)\s*[.:]\s+(?=\S)", text)
    if m:
        got, left = read(m[1])
        if got and not re.sub(r"[\W_]+", "", _FILLER.sub("", left)):
            return got, text[m.end():]
    return {}, text
