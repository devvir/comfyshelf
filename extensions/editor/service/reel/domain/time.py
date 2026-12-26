"""Time in an edit.

A project has a frame rate, and every position and length on its timeline is a whole number of frames at that rate:
cuts are always on a frame, and nothing drifts. A source is read in seconds (a `Fraction`, so 1001/30000 stays exact),
since its own rate may differ from the project's.
"""
from fractions import Fraction

Seconds = Fraction
Frames = int


def rate_of(value: "str | int | float | Fraction") -> Fraction:
    """A frame rate from "30000/1001", "29.97", 30 or a Fraction. Common decimal NTSC rates become their exact form."""
    if isinstance(value, Fraction):
        r = value
    elif isinstance(value, str) and "/" in value:
        n, d = value.split("/", 1)
        r = Fraction(int(n), int(d))
    else:
        r = Fraction(str(value))
    for exact in (Fraction(24000, 1001), Fraction(30000, 1001), Fraction(60000, 1001)):
        if r != exact and abs(r - exact) < Fraction(1, 100):
            return exact
    if r <= 0:
        raise ValueError("A frame rate must be above zero.")
    return r


def frames(seconds: Seconds, rate: Fraction) -> Frames:
    """The frame a time falls on (rounded to the nearest)."""
    return round(seconds * rate)


def seconds(n: Frames, rate: Fraction) -> Seconds:
    """When a frame starts."""
    return Fraction(n) / rate
