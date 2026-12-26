from ..parts import Piece, Service

KIND = "blur"


def filters(p: dict, piece: Piece) -> list[Service]:
    return [Service("avfilter.gblur", {"av.sigma": p["radius"] * piece.scale})] if p["radius"] else []
