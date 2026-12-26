"""A fade: the picture through brightness (black at 0, unchanged at 1), the sound through its level in dB (-60 is
silence, 0 unchanged). Fades too long for the clip together
are shortened in proportion, so they never cross."""
from ..parts import Piece, Service, ramp

KIND = "fade"
SILENT = -60.0


def filters(p: dict, piece: Piece) -> list[Service]:
    n = piece.length
    fin, fout = round(p["fade_in"] * piece.rate), round(p["fade_out"] * piece.rate)
    if fin + fout > n:  # a clip too short for both: each shrinks in proportion
        fin = fin * n // (fin + fout)
        fout = n - fin
    ramps = []  # (from frame, to frame, picture from, picture to, sound from, sound to)
    if fin > 0:
        ramps.append((0, fin, 0.0, 1.0, SILENT, 0.0))
    if fout > 0:
        ramps.append((n - fout, n - 1, 1.0, 0.0, 0.0, SILENT))
    out = []
    for a, b, pa, pb, sa, sb in ramps:
        level = ramp(piece, a, b, pa, pb, neutral=1.0) if p["picture"] else None
        if level:
            out.append(Service("brightness", {"level": level, "alpha": 1}))
        db = ramp(piece, a, b, sa, sb, neutral=0.0) if p["sound"] else None
        if db:
            out.append(Service("volume", {"level": db}))
    return out
