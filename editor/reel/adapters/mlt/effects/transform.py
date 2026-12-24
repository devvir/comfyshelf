"""Transform through Qt's filters: qtcrop makes the cut edges see-through, keeping the frame's size, and qtblend
scales, places, turns and fades the picture on a see-through frame. Sizes are in the project's pixels; both filters
scale them to the size being rendered (a small preview)."""
from ..parts import Piece, Service

KIND = "transform"
STILL = {"scale": 100.0, "x": 0.0, "y": 0.0, "rotation": 0.0, "opacity": 100.0}


def filters(p: dict, piece: Piece) -> list[Service]:
    W, H = piece.width, piece.height
    out = []
    l, r, t, b = (p[k] / 100 for k in ("crop_left", "crop_right", "crop_top", "crop_bottom"))
    if l or r or t or b:
        out.append(Service("qtcrop", {"rect": f"{l * W:.3f} {t * H:.3f} {(1 - l - r) * W:.3f} {(1 - t - b) * H:.3f}",
                                      "color": "#00000000", "radius": 0}))

    def at(frame: int) -> dict:
        # Each moving setting at a frame of the clip, in a straight line in time: the start values as the clip
        # begins, the end values as it ends (just after its last frame). In time, a part of a split clip moves
        # exactly as that stretch of the whole clip did.
        share = frame / piece.length
        return {k: p[k] + ((p["end_" + k] - p[k]) * share if p["move"] else 0.0) for k in STILL}

    first, last = at(piece.start), at(piece.end - 1)
    if all(abs(v[k] - STILL[k]) < 1e-9 for v in (first, last) for k in STILL):
        return out

    def rect(v: dict) -> str:
        w, h = W * v["scale"] / 100, H * v["scale"] / 100
        x, y = (W - w) / 2 + W * v["x"] / 100, (H - h) / 2 + H * v["y"] / 100
        return f"{x:.3f} {y:.3f} {w:.3f} {h:.3f} {v['opacity'] / 100:.4f}"

    n = piece.frames - 1
    keyed = (lambda f: lambda a, b: f(a) if f(a) == f(b) else f"0={f(a)};{n}={f(b)}")
    out.append(Service("qtblend", {"rect": keyed(rect)(first, last),
                                   "rotation": keyed(lambda v: f"{v['rotation']:.3f}")(first, last),
                                   "rotate_center": 1, "compositing": 0, "background_color": 0}))
    return out
