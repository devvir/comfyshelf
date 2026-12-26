"""Transform: the picture's size, place, turn and see-through, and a crop. With Move on, the picture goes from these
settings as the clip begins to the end settings as it ends, in a straight line in time.

A split cuts the movement where the clip is cut: each part moves through its own share. Two parts join back when
together they make one straight movement."""
from . import EffectKind, Param, Value

MOVING = ("scale", "x", "y", "rotation", "opacity")  # the settings a movement carries, each with an end_ twin
CROP = ("crop_left", "crop_right", "crop_top", "crop_bottom")


def _ends(p: dict[str, Value]) -> dict[str, tuple[float, float]]:
    """Each moving setting's value at the start and at the end (the same twice when the picture does not move)."""
    return {k: (float(p[k]), float(p["end_" + k]) if p["move"] else float(p[k])) for k in MOVING}


def _settings(p: dict[str, Value], ends: dict[str, tuple[float, float]]) -> dict[str, Value]:
    move = any(abs(a - b) > 1e-9 for a, b in ends.values())
    out: dict[str, Value] = {**p, "move": move}
    for k, (a, b) in ends.items():
        out[k], out["end_" + k] = a, b if move else a
    return out


def _split(p: dict[str, Value], at: float) -> tuple[dict[str, Value], dict[str, Value]]:
    if not p["move"]:  # the end settings wait, unchanged, for Move to be switched on
        return dict(p), dict(p)
    ends = _ends(p)
    mid = {k: a + (b - a) * at for k, (a, b) in ends.items()}
    return (_settings(p, {k: (a, mid[k]) for k, (a, _) in ends.items()}),
            _settings(p, {k: (mid[k], b) for k, (_, b) in ends.items()}))


def _join(a: dict[str, Value], b: dict[str, Value], at: float) -> dict[str, Value] | None:
    if any(a[k] != b[k] for k in CROP):
        return None
    if not a["move"] and not b["move"]:
        return dict(a) if a == b else None
    ea, eb = _ends(a), _ends(b)
    whole = {}
    for k in MOVING:
        (s, m), (m2, e) = ea[k], eb[k]
        straight = abs(m - m2) < 1e-6 and abs((s + (e - s) * at) - m) < 1e-6 * max(1.0, abs(e - s))
        if not straight:
            return None
        whole[k] = (s, e)
    return _settings(a, whole)


def _param(name, label, tip, default, lo, hi, step, when=""):
    return Param(name, "number", label, tip, default, lo, hi, step, when=when)


START = (
    _param("scale", "Size", "Percent of the frame's size. Below 100 shows what is underneath around it.", 100.0, 1.0, 400.0, 1.0),
    _param("x", "Across", "Where the middle of the picture is, left to right, in percent of the frame's width. 0 is centred.", 0.0, -100.0, 100.0, 0.5),
    _param("y", "Up and down", "Where the middle of the picture is, top to bottom, in percent of the frame's height. 0 is centred.", 0.0, -100.0, 100.0, 0.5),
    _param("rotation", "Turn", "Degrees, clockwise, around the picture's middle.", 0.0, -360.0, 360.0, 1.0),
    _param("opacity", "Opacity", "Percent. Below 100 lets what is underneath show through.", 100.0, 0.0, 100.0, 1.0),
)

KIND = EffectKind(
    name="transform",
    label="Transform",
    tip="Resizes, moves, turns, crops or fades the picture. Over another video track it makes a picture in picture.",
    applies_to="video",
    params=(
        *START,
        _param("crop_left", "Crop left", "Percent of the width cut from the left.", 0.0, 0.0, 49.0, 0.5),
        _param("crop_right", "Crop right", "Percent of the width cut from the right.", 0.0, 0.0, 49.0, 0.5),
        _param("crop_top", "Crop top", "Percent of the height cut from the top.", 0.0, 0.0, 49.0, 0.5),
        _param("crop_bottom", "Crop bottom", "Percent of the height cut from the bottom.", 0.0, 0.0, 49.0, 0.5),
        Param("move", "bool", "Move", "Goes from the settings above at the clip's start to the end settings below at its end.", False),
        *(_param("end_" + p.name, "End " + p.label[0].lower() + p.label[1:], p.tip, p.default, p.min, p.max, p.step, when="move") for p in START),
    ),
    split=_split,
    join=_join,
)
