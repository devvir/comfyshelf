"""Small pieces the compiler and the kind files share: an MLT service with properties, and animated values."""
from dataclasses import dataclass, field
from fractions import Fraction


@dataclass(frozen=True)
class Service:
    """An MLT filter or transition: its service name and properties. A filter `from_source` counts its frames from
    the start of the clip's producer rather than from the part shown (vidstab reads motion measured that way)."""
    service: str
    props: dict = field(default_factory=dict)
    from_source: bool = False


@dataclass(frozen=True)
class Piece:
    """The part of a clip one playlist entry shows: frames `start`..`end` of the clip's own length `length`."""
    start: int
    end: int
    length: int
    rate: Fraction
    locate: object  # media id -> location, for effects that read a file (a LUT)
    width: int = 0  # the project's frame, in its own pixels
    height: int = 0
    scale: float = 1.0  # the size being rendered over the project's: below 1 for a preview. Filters get frames at the
                        # rendered size, so a size in the project's pixels is multiplied by it.
    motion: object = None  # (measuring settings) -> the clip's measured motion file at this scale, or None if not measured

    @property
    def frames(self) -> int:
        return self.end - self.start


def ramp(piece: Piece, a: int, b: int, va: float, vb: float, neutral: float) -> str | None:
    """An animated value for a piece: va until clip frame a, then straight to vb at clip frame b, then vb. Positions are
    written relative to the piece. None when the value stays at `neutral` (no change) across the whole piece."""
    def value(f: int) -> float:
        if f <= a:
            return va
        if f >= b:
            return vb
        return va + (vb - va) * (f - a) / (b - a)
    lo, hi = piece.start, piece.end - 1
    points = sorted({lo, hi, *(f for f in (a, b) if lo < f < hi)})
    values = [(f - lo, value(f)) for f in points]
    if all(abs(v - neutral) < 1e-9 for _, v in values):
        return None
    return ";".join(f"{p}={v:.6f}" for p, v in values)
