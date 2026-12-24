from ..parts import Piece, Service

KIND = "volume"


def filters(p: dict, piece: Piece) -> list[Service]:
    return [Service("volume", {"level": p["gain_db"]})] if p["gain_db"] else []
