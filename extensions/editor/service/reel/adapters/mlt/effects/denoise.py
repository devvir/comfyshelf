from ..parts import Piece, Service

KIND = "denoise"


def filters(p: dict, piece: Piece) -> list[Service]:
    s = p["strength"]
    if not s:
        return []
    # hqdn3d's own balance at its default of 4: spatial 4, chroma 3, temporal 6 and 4.5
    return [Service("avfilter.hqdn3d", {"av.luma_spatial": s, "av.chroma_spatial": s * 0.75, "av.luma_tmp": s * 1.5, "av.chroma_tmp": s * 1.125})]
