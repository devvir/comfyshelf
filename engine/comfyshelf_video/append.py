"""A new part after a video, as an ffmpeg merge would join them: every packet of the video copied as it is (its
picture and its sound), then the part's. The video is never encoded again, so what it shows stays exactly as it was.
The part must be encoded alike (the same codec and encoder settings, size and pixel format): a decoder reads the
whole video with the video's settings. A part that is not is refused, never made to fit by encoding the video again.
Pure PyAV, so it can be tested without an engine."""
from __future__ import annotations

import io
from fractions import Fraction

import av

# the rates videos are made at: whole numbers, and the NTSC ones (23.976, 29.97...). A rate read from a joined video
# is within a few parts in a hundred thousand of one of them; 24 and 23.976 are a part in a thousand apart.
RATES = [*range(1, 241), *(k * 1000 / 1001 for k in (24, 30, 48, 60, 120))]
NEAR = 4e-4


def as_made(fps: float) -> float:
    """The rate a video was made at, from the rate it reads: the nearest usual rate when it is that close, else as read.
    Each join shifts a video's average rate a little (16 fps reads 15.9988 after one extension)."""
    best = min(RATES, key=lambda r: abs(r - fps))
    return float(best) if abs(best - fps) <= NEAR * best else float(fps)


def rate_of(source) -> float:
    """The rate the video was encoded at, which the part must be encoded at too (the encoder writes it in its settings):
    the rate its stream says, when it is one ComfyUI encodes at (three decimals at most); else the usual rate its
    average is close to (as_made)."""
    with av.open(_rewound(source)) as c:
        s = c.streams.video[0]
        said = s.codec_context.framerate or s.base_rate
        if said and 1000 % Fraction(said).denominator == 0:
            return float(said)
        return as_made(float(s.average_rate or s.guessed_rate or 16))


def _rewound(f):
    if isinstance(f, io.BytesIO):
        f.seek(0)
    return f


_FIELDS = ("codec", "encoder settings", "width", "height", "pixel format", "colour primaries", "colour transfer", "colour matrix", "colour range")


def _signature(stream) -> tuple:
    cc = stream.codec_context
    return (stream.codec.canonical_name, bytes(cc.extradata or b""), stream.width, stream.height, cc.pix_fmt,
            cc.color_primaries, cc.color_trc, cc.colorspace, cc.color_range)


class Mismatch(ValueError):
    pass


def _packets(container, stream):
    """The stream's packets in order, each with a decoding time (as ComfyUI's join gives the ones without)."""
    pending = []
    for p in container.demux(stream):
        if p.dts is None:
            if p.pts is not None:
                pending.append(p)
            continue
        if pending:
            dts = p.dts
            for lead in reversed(pending):
                dts -= lead.duration or p.duration or 1
                lead.dts = dts
            yield from pending
            pending.clear()
        yield p
    if pending:
        for q in pending:
            q.dts = q.pts
        yield from pending


def append(source, part) -> io.BytesIO:
    """The video (a path or a buffer) with the part (an encoded video, alike) after it, as a new file in the video's
    container. Mismatch: the part is not encoded alike; nothing is written."""
    out = io.BytesIO()
    with av.open(_rewound(source)) as src, av.open(_rewound(part)) as add:
        sv, pv = src.streams.video[0], add.streams.video[0]
        a, b = _signature(sv), _signature(pv)
        if a != b:
            raise Mismatch(", ".join(f for f, x, y in zip(_FIELDS, a, b) if x != y))
        fmt = "mp4" if src.format.name.startswith("mov") else src.format.name.split(",")[0]
        with av.open(out, mode="w", format=fmt) as dst:
            for k, v in src.metadata.items():
                dst.metadata[k] = v
            streams = {s: dst.add_stream_from_template(s, opaque=True) for s in src.streams if s.type in ("video", "audio") and s.codec_context is not None}
            ov = streams[sv]
            end = Fraction(0)
            for p in src.demux(*streams):  # the video's packets, picture and sound, as they are
                if p.dts is None:
                    continue
                if p.stream is sv and p.pts is not None:
                    end = max(end, Fraction(p.pts + (p.duration or 0)) * p.time_base)
                p.stream = streams[p.stream]
                dst.mux(p)
            origin = None
            for p in _packets(add, pv):  # then the part's, from where the video ends
                tb = p.time_base
                if origin is None:
                    origin = Fraction(p.pts if p.pts is not None else p.dts) * tb
                if p.pts is not None:
                    p.pts = round((Fraction(p.pts) * tb - origin + end) / tb)
                p.dts = round((Fraction(p.dts) * tb - origin + end) / tb)
                p.stream = ov
                dst.mux(p)
    out.seek(0)
    return out
