from ..parts import Piece, Service

KIND = "color"


def filters(p: dict, piece: Piece) -> list[Service]:
    out = []
    if (p["brightness"], p["contrast"], p["saturation"], p["gamma"]) != (0.0, 1.0, 1.0, 1.0):
        out.append(Service("avfilter.eq", {"av.brightness": p["brightness"], "av.contrast": p["contrast"],
                                           "av.saturation": p["saturation"], "av.gamma": p["gamma"]}))
    if p["hue"]:
        out.append(Service("avfilter.hue", {"av.h": p["hue"]}))
    return out
