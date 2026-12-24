from ..parts import Piece, Service

KIND = "lut"


def filters(p: dict, piece: Piece) -> list[Service]:
    return [Service("avfilter.lut3d", {"av.file": piece.locate(p["file"]), "av.interp": "tetrahedral"})]
