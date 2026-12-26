from ..parts import Piece, Service

KIND = "color_balance"


def filters(p: dict, piece: Piece) -> list[Service]:
    if not any(p.values()):
        return []
    return [Service("avfilter.colorbalance", {f"av.{k}": v for k, v in p.items()})]
