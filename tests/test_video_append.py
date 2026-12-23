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


def test_a_part_encoded_otherwise_is_refused_and_the_video_never_encoded_again():
    video = _encode(32, 16)
    with pytest.raises(append.Mismatch, match="width"):
        append.append(video, _encode(16, 16, size=(80, 48)))
    with pytest.raises(append.Mismatch, match="encoder settings"):
        append.append(video, _encode(16, 16, crf="30"))


def test_the_rate_is_the_one_the_video_was_encoded_at():
    assert append.rate_of(_encode(16, 16)) == 16.0 and append.rate_of(_encode(16, 23.976)) == 23.976
    assert append.as_made(329728 / 20609) == 16.0 and append.as_made(1981440 / 66043) == 30.0  # an average a join shifted
    assert append.as_made(23.9759) == 24000 / 1001 and append.as_made(24.0) == 24.0 and append.as_made(17.5) == 17.5
