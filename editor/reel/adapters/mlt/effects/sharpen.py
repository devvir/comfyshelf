from ..parts import Piece, Service

KIND = "sharpen"


def filters(p: dict, piece: Piece) -> list[Service]:
    if not p["amount"]:
        return []
    size = max(3, round(5 * piece.scale) // 2 * 2 + 1)  # 5 pixels of the export, odd, as unsharp wants
    return [Service("avfilter.unsharp", {"av.luma_msize_x": size, "av.luma_msize_y": size, "av.luma_amount": p["amount"]})]
