"""Text through MLT's qtext filter, drawn by Qt. Sizes are in pixels of the size being rendered, worked out from the frame's
height, so a preview shows the text as the export will."""
from ..parts import Piece, Service

KIND = "text"
FAMILY = {"Sans": "Sans Serif", "Serif": "Serif", "Mono": "Monospace"}  # fontconfig's generic names
MARGIN = 0.05  # of the frame, kept clear around the text


def _colour(hex_rgb: str, alpha: float = 1.0) -> str:
    return f"0x{hex_rgb[1:]}{round(alpha * 255):02x}"


def filters(p: dict, piece: Piece) -> list[Service]:
    if not p["text"].strip():
        return []
    W, H = piece.width * piece.scale, piece.height * piece.scale
    size = H * p["size"] / 100
    n = piece.length
    fin, fout = round(p["fade_in"] * piece.rate), round(p["fade_out"] * piece.rate)
    if fin + fout > n:  # a clip too short for both: each shrinks in proportion
        fin = fin * n // (fin + fout)
        fout = n - fin
    props = {
        "argument": p["text"],
        "geometry": f"{W * MARGIN:.2f} {H * MARGIN:.2f} {W * (1 - 2 * MARGIN):.2f} {H * (1 - 2 * MARGIN):.2f}",
        "family": FAMILY[p["font"]],
        "weight": 700 if p["bold"] else 400,
        "size": round(size, 2),
        "fgcolour": _colour(p["color"]),
        "olcolour": _colour(p["outline_color"]),
        "outline": round(size * p["outline"] / 100, 2),
        "bgcolour": _colour(p["box_color"], p["box_opacity"] / 100) if p["box"] else "0x00000000",
        "pad": round(size * 0.3, 2) if p["box"] else 0,
        "halign": {"Left": "left", "Centre": "center", "Right": "right"}[p["align"]],
        "valign": {"Top": "top", "Middle": "middle", "Bottom": "bottom"}[p["place"]],
    }
    if fin or fout:
        def shown(f: int) -> float:
            if fin and f < fin:
                return f / fin
            if fout and f > n - 1 - fout:
                return (n - 1 - f) / fout
            return 1.0
        # straight lines between the frames where the fades start and end, as seen from this piece
        lo, hi = piece.start, piece.end - 1
        points = sorted({lo, hi, *(f for f in (fin, n - 1 - fout) if lo < f < hi)})
        props["opacity"] = ";".join(f"{f - lo}={shown(f):.4f}" for f in points)
    return [Service("qtext", props)]
