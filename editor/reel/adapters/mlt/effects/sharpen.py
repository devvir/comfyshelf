from ..parts import Piece, Service

KIND = "sharpen"


def filters(p: dict, piece: Piece) -> list[Service]:
    if not p["amount"]:
        return []
    return [Service("avfilter.unsharp", {"av.luma_msize_x": 5, "av.luma_msize_y": 5, "av.luma_amount": p["amount"]})]
