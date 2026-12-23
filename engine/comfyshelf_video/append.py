"""A new part after a video, as an ffmpeg merge would join them: every packet of the video copied as it is (its
picture and its sound), then the part's. The video is never encoded again, so what it shows stays exactly as it was.
The part is encoded like the video (encode_like): the same codec, pixel format, colour tags and frame rate, read from
the video itself. When the encoder's header still differs from the video's (a video encoded with other settings), the
part carries its own header in its stream, as an ffmpeg merge of two different files does: decoders read it there.
Only a part of another codec, size or pixel format is refused, never made to fit by encoding the video again.
Pure PyAV, so it can be tested without an engine."""
from __future__ import annotations

import io
import itertools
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


ENCODERS = {"h264": "libx264"}
CRF = "18"  # ComfyUI's own (video_types.video_encoder_options): what its Save video encodes with


def encode_like(source, frames, rate: float) -> io.BytesIO:
    """Frames (each an RGB uint8 array, height × width × 3) encoded like the video: its codec, pixel format and colour
    tags (primaries, transfer, matrix, range), at the rate it was encoded at. Mismatch: a codec this cannot encode."""
    from av.video.reformatter import ColorRange
    out = io.BytesIO()
    with av.open(_rewound(source)) as src:
        s = src.streams.video[0]
        cc = s.codec_context
        name = ENCODERS.get(s.codec.canonical_name)
        if name is None:
            raise Mismatch(f"codec ({s.codec.canonical_name})")
        tags = (cc.color_primaries, cc.color_trc, cc.colorspace, cc.color_range)
        pix = cc.pix_fmt
    frames = iter(frames)
    first = next(frames)
    with av.open(out, mode="w", format="mp4") as dst:
        v = dst.add_stream(name, rate=Fraction(rate).limit_denominator(1001000))
        v.width, v.height, v.pix_fmt, v.options = first.shape[1], first.shape[0], pix, {"crf": CRF}
        v.codec_context.color_primaries, v.codec_context.color_trc, v.codec_context.colorspace, v.codec_context.color_range = tags
        for img in itertools.chain((first,), frames):
            f = av.VideoFrame.from_ndarray(img, format="rgb24")
            f = f.reformat(format=pix, dst_colorspace=tags[2] or None, dst_color_range=tags[3] or ColorRange.MPEG)
            f.color_primaries, f.color_trc, f.colorspace, f.color_range = tags
            for p in v.encode(f):
                dst.mux(p)
        for p in v.encode(None):
            dst.mux(p)
    out.seek(0)
    return out


def _avcc_sets(extradata: bytes) -> tuple[int, list[bytes]] | None:
    """An H.264 header's (avcC) length size and parameter sets (SPS, then PPS); None for any other header."""
    d = bytes(extradata or b"")
    if len(d) < 7 or d[0] != 1:
        return None
    size, at, sets = (d[4] & 3) + 1, 6, []
    for count in (d[5] & 0x1F, None):
        if count is None:
            if at >= len(d):
                return None
            count, at = d[at], at + 1
        for _ in range(count):
            n = int.from_bytes(d[at:at + 2], "big")
            sets.append(d[at + 2:at + 2 + n])
            at += 2 + n
    return size, sets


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
        differ = [f for f, x, y in zip(_FIELDS, a, b) if x != y]
        if differ and differ != ["encoder settings"]:
            raise Mismatch(", ".join(differ))
        inband = None  # the part's own header, put before each of its keyframes when the video's differs
        if differ:
            sets = _avcc_sets(pv.codec_context.extradata)
            if sets is None or _avcc_sets(sv.codec_context.extradata) is None:
                raise Mismatch("encoder settings")
            size, nals = sets
            inband = b"".join(len(n).to_bytes(size, "big") + n for n in nals)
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
                if inband and p.is_keyframe:
                    q = av.Packet(inband + bytes(p))
                    q.pts, q.dts, q.duration, q.time_base, q.is_keyframe = p.pts, p.dts, p.duration, p.time_base, True
                    p = q
                p.stream = ov
                dst.mux(p)
    out.seek(0)
    return out
