"""Stabilise with vid.stab (MLT's vidstab filter), from the clip's motion measured beforehand."""
from ..parts import Piece, Service

KIND = "stabilise"
ACCURACY = 15  # the most careful measuring: done once per clip, so worth the time


def measure(p: dict) -> dict:
    return {"shakiness": round(p["shakiness"]), "accuracy": ACCURACY, "tripod": 1 if p["tripod"] else 0}


def filters(p: dict, piece: Piece) -> list[Service]:
    results = piece.motion(measure(p)) if piece.motion else None
    if not results:  # not measured yet: drawn as it is, unsteady
        return []
    edges = {"Zoom": {"optzoom": 1, "crop": 0}, "Adaptive": {"optzoom": 2, "crop": 0}, "Black": {"optzoom": 0, "crop": 1}}[p["edges"]]
    return [Service("vidstab", {"results": results, "smoothing": max(1, round(p["smoothing"] * piece.rate)),
                                "tripod": 1 if p["tripod"] else 0, "relative": 1, **edges}, from_source=True)]
