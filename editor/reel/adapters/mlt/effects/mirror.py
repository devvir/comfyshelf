from ..parts import Piece, Service

KIND = "mirror"


def filters(p: dict, piece: Piece) -> list[Service]:
    return ([Service("avfilter.hflip", {})] if p["horizontal"] else []) + ([Service("avfilter.vflip", {})] if p["vertical"] else [])
