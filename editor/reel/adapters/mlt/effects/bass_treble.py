from ..parts import Piece, Service

KIND = "bass_treble"


def filters(p: dict, piece: Piece) -> list[Service]:
    # A curve of gains: the bass shelf up to 100 Hz easing to flat by 300 Hz, the treble shelf from 8 kHz easing
    # in from 3 kHz. MLT 7.22 passes the biquad filters (avfilter.bass, treble, equalizer) through untouched,
    # so the curve is applied with firequalizer.
    bass, treble = p["bass"], p["treble"]
    if not bass and not treble:
        return []
    curve = f"entry(0,{bass});entry(100,{bass});entry(300,0);entry(3000,0);entry(8000,{treble});entry(24000,{treble})"
    return [Service("avfilter.firequalizer", {"av.gain_entry": curve})]
