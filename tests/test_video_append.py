"""engine/comfyshelf_video/append.py: Extend joins a new part after a video as an ffmpeg merge would. The video's
packets are copied as they are, so a video extended again and again keeps every earlier part exactly."""
import importlib.util
import io
from fractions import Fraction
from pathlib import Path

import pytest

av = pytest.importorskip("av")
np = pytest.importorskip("numpy")

spec = importlib.util.spec_from_file_location("append", Path(__file__).resolve().parent.parent / "engine" / "comfyshelf_video" / "append.py")
append = importlib.util.module_from_spec(spec)
spec.loader.exec_module(append)


def _encode(frames: int, fps: float, start: int = 0, size=(64, 48), audio=False, crf="18") -> io.BytesIO:
    """A clip as ComfyUI's Create video makes one: H.264, yuv420p, the rate rounded to three decimals."""
    out = io.BytesIO()
    with av.open(out, mode="w", format="mp4") as c:
        v = c.add_stream("libx264", rate=Fraction(round(fps * 1000), 1000))
        v.width, v.height, v.pix_fmt = size[0], size[1], "yuv420p"
        v.options = {"crf": crf}
        a = c.add_stream("aac", rate=48000, layout="stereo") if audio else None
        for i in range(frames):
            img = np.full((size[1], size[0], 3), (start + i) * 7 % 256, dtype=np.uint8)
            c.mux(v.encode(av.VideoFrame.from_ndarray(img, format="rgb24")))
        c.mux(v.encode(None))
        if a:
            n = round(frames / fps * 48000)
            f = av.AudioFrame.from_ndarray(np.zeros((2, n), dtype=np.float32), format="fltp", layout="stereo")
            f.sample_rate, f.pts = 48000, 0
            c.mux(a.encode(f))
            c.mux(a.encode(None))
    out.seek(0)
    return out


def _video_packets(f) -> list[bytes]:
    f.seek(0)
    with av.open(f) as c:
        return [bytes(p) for p in c.demux(c.streams.video[0]) if p.size]


def _frames(f) -> int:
    f.seek(0)
    with av.open(f) as c:
        return sum(1 for _ in c.decode(video=0))


def test_every_earlier_part_stays_exactly_as_it_was_through_many_extensions():
    video, made = _encode(81, 16), 81
    for n in range(8):  # the rate it reads drifts with each join; the part is made at the rate it was made at
        rate = append.rate_of(video)
        assert rate == 16.0
        before = _video_packets(video)
        video = append.append(video, _encode(80, rate, start=made))
        made += 80
        assert _video_packets(video)[:len(before)] == before, f"extension {n + 1} changed the video"
        assert _frames(video) == made
    video.seek(0)
    with av.open(video) as c:
        dts = [p.dts for p in c.demux(c.streams.video[0]) if p.dts is not None]
    assert dts == sorted(dts) and len(set(dts)) == len(dts)  # in order: any player reads it


def test_the_videos_sound_is_copied_as_it_is():
    video = _encode(32, 16, audio=True)
    video.seek(0)
    with av.open(video) as c:
        sound = [bytes(p) for p in c.demux(c.streams.audio[0]) if p.size]
    joined = append.append(video, _encode(16, 16, start=32))
    with av.open(joined) as c:
        assert [bytes(p) for p in c.demux(c.streams.audio[0]) if p.size] == sound


def _decoded(f) -> list:
    f.seek(0)
    with av.open(f) as c:
        return [fr.to_ndarray(format="rgb24") for fr in c.decode(video=0)]


def test_a_part_of_another_size_is_refused_and_the_video_never_encoded_again():
    with pytest.raises(append.Mismatch, match="width"):
        append.append(_encode(32, 16), _encode(16, 16, size=(80, 48)))


def test_a_part_whose_encoder_header_differs_carries_its_own_and_the_video_stays_exactly_as_it_was():
    """A video encoded with other settings (an older ComfyUI, other colour tags): the part's header goes in its own
    stream, as an ffmpeg merge does. The video's packets are copied as they are, and every frame of both decodes."""
    video, part = _encode(32, 16), _encode(17, 16, start=32, crf="30")
    joined = append.append(video, part)
    assert _video_packets(joined)[:len(_video_packets(video))] == _video_packets(video)
    frames = _decoded(joined)
    assert len(frames) == 49
    assert all(np.array_equal(a, b) for a, b in zip(frames[:32], _decoded(video)))
    assert all(np.array_equal(a, b) for a, b in zip(frames[32:], _decoded(part)))
    again = append.append(joined, _encode(16, 16, start=49, crf="30"))  # extended again
    assert len(_decoded(again)) == 65


def test_the_part_is_encoded_with_the_videos_own_settings():
    """Colour tags and pixel format read from the video: the headers match, and the part's colours are read alike."""
    from av.video.reformatter import ColorPrimaries, ColorRange, ColorTrc
    video = io.BytesIO()
    with av.open(video, mode="w", format="mp4") as c:  # tagged BT.709 throughout, as an older ComfyUI wrote it
        v = c.add_stream("libx264", rate=16)
        v.width, v.height, v.pix_fmt, v.options = 64, 48, "yuv420p", {"crf": "18"}
        v.codec_context.color_primaries, v.codec_context.color_trc, v.codec_context.colorspace = ColorPrimaries.BT709, ColorTrc.BT709, 1
        v.codec_context.color_range = ColorRange.MPEG
        for i in range(16):
            c.mux(v.encode(av.VideoFrame.from_ndarray(np.full((48, 64, 3), i * 9, dtype=np.uint8), format="rgb24")))
        c.mux(v.encode(None))
    part = append.encode_like(video, (np.full((48, 64, 3), 200, dtype=np.uint8) for _ in range(8)), 16.0)
    video.seek(0)
    with av.open(video) as a, av.open(part) as b:
        assert bytes(a.streams.video[0].codec_context.extradata) == bytes(b.streams.video[0].codec_context.extradata)


def test_the_rate_is_the_one_the_video_was_encoded_at():
    assert append.rate_of(_encode(16, 16)) == 16.0 and append.rate_of(_encode(16, 23.976)) == 23.976
    assert append.as_made(329728 / 20609) == 16.0 and append.as_made(1981440 / 66043) == 30.0  # an average a join shifted
    assert append.as_made(23.9759) == 24000 / 1001 and append.as_made(24.0) == 24.0 and append.as_made(17.5) == 17.5
