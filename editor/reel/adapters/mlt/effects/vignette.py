from ..parts import Piece, Service

KIND = "vignette"


def filters(p: dict, piece: Piece) -> list[Service]:
    # the lens angle: wider is darker corners (ffmpeg's default, a fifth of pi, is about strength 0.4)
    return [Service("avfilter.vignette", {"av.angle": 0.1 + 1.3 * p["strength"]})] if p["strength"] else []
