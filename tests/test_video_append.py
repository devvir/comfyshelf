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


def _encode(frames: int, fps: float, start: int = 0, size=(64, 48), audio=False, crf="18", more=None) -> io.BytesIO:
    """A clip as ComfyUI's Create video makes one: H.264, yuv420p, the rate rounded to three decimals."""
    out = io.BytesIO()
    with av.open(out, mode="w", format="mp4") as c:
        v = c.add_stream("libx264", rate=Fraction(round(fps * 1000), 1000))
        v.width, v.height, v.pix_fmt = size[0], size[1], "yuv420p"
        v.options = {"crf": crf, **(more or {})}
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


# ---------------------------------------------------------------- the new part's own sound
def _tone(seconds: float, hz: int, rate: int = 48000, channels: int = 2):
    return np.tile(0.5 * np.sin(2 * np.pi * hz * np.arange(round(seconds * rate)) / rate).astype(np.float32), (channels, 1)), rate


def _with_tone(frames: int, fps: float, hz: int) -> io.BytesIO:
    out, (snd, rate) = io.BytesIO(), _tone(frames / fps, hz)
    with av.open(out, mode="w", format="mp4") as c:
        v = c.add_stream("libx264", rate=Fraction(fps))
        v.width, v.height, v.pix_fmt, v.options = 64, 48, "yuv420p", {"crf": "18"}
        a = c.add_stream("aac", rate=rate, layout="stereo")
        for i in range(frames):
            c.mux(v.encode(av.VideoFrame.from_ndarray(np.full((48, 64, 3), i * 7 % 256, dtype=np.uint8), format="rgb24")))
        c.mux(v.encode(None))
        f = av.AudioFrame.from_ndarray(snd, format="fltp", layout="stereo")
        f.sample_rate, f.pts = rate, 0
        c.mux(a.encode(f))
        c.mux(a.encode(None))
    out.seek(0)
    return out


def _pitch(f, start: float, seconds: float) -> float:
    """The loudest pitch heard in a stretch of the file (0: silence), placed by the packets' own times."""
    f.seek(0)
    with av.open(f) as c:
        rate, got = c.streams.audio[0].rate, []
        track = np.zeros(int(60 * rate), np.float32)
        for x in c.decode(audio=0):
            at = round(float(x.pts * x.time_base) * rate)
            y = x.to_ndarray()[0]
            if at >= 0:
                track[at:at + len(y)] = y
        got = track[round(start * rate):round((start + seconds) * rate)]
    if np.abs(got).max() < 0.01:
        return 0.0
    return float(np.fft.rfftfreq(len(got), 1 / rate)[np.abs(np.fft.rfft(got * np.hanning(len(got)))).argmax()])


def test_a_part_with_sound_goes_after_the_videos_sound_which_stays_as_it_was():
    video = _with_tone(48, 24, 440)  # two seconds
    with av.open(video) as c:
        before = [bytes(p) for p in c.demux(c.streams.audio[0]) if p.size]
    joined = append.append(video, _encode(48, 24, start=48), _tone(2, 880))
    with av.open(joined) as c:
        assert [bytes(p) for p in c.demux(c.streams.audio[0]) if p.size][:len(before)] == before
        assert float(c.duration / av.time_base) == pytest.approx(4, abs=0.08)
    assert _pitch(joined, 0.5, 1) == pytest.approx(440, abs=5) and _pitch(joined, 2.2, 1.5) == pytest.approx(880, abs=5)
    again = append.append(joined, _encode(24, 24, start=96), _tone(1, 220))  # and again
    assert _pitch(again, 2.2, 1.5) == pytest.approx(880, abs=5) and _pitch(again, 4.2, 0.7) == pytest.approx(220, abs=5)


def test_a_part_with_sound_after_a_silent_video_is_heard_where_it_begins():
    joined = append.append(_encode(32, 16), _encode(32, 16, start=32), _tone(2, 660, rate=44100, channels=1))
    assert _pitch(joined, 0.2, 1.6) == 0 and _pitch(joined, 2.2, 1.6) == pytest.approx(660, abs=5)
    assert _frames(joined) == 64


def test_sound_of_another_kind_is_kept_by_writing_the_track_again():
    """A video whose sound is not AAC: one track, both heard."""
    src = _with_tone(48, 24, 440)
    out = io.BytesIO()
    with av.open(src) as a, av.open(out, mode="w", format="mp4") as b:
        v = b.add_stream_from_template(a.streams.video[0])
        s = b.add_stream("libmp3lame", rate=48000, layout="stereo")
        for p in a.demux(a.streams.video[0]):
            if p.dts is not None:
                p.stream = v
                b.mux(p)
        a.seek(0)
        for f in a.decode(audio=0):
            f.pts = None
            b.mux(s.encode(f))
        b.mux(s.encode(None))
    joined = append.append(out, _encode(48, 24, start=48), _tone(2, 880))
    assert _pitch(joined, 0.5, 1) == pytest.approx(440, abs=5) and _pitch(joined, 2.3, 1.4) == pytest.approx(880, abs=5)


def test_a_part_at_another_rate_lasts_as_long_and_leaves_out_the_frame_the_two_share():
    assert append.at_rate(81, 16, 16) == list(range(1, 81))
    down = append.at_rate(121, 24, 16)
    assert len(down) == 80 and down[:4] == [2, 3, 4, 6] and down[-1] == 120
    up = append.at_rate(81, 16, 24)
    assert len(up) == 120 and up[0] == 1 and up[-1] == 80 and up == sorted(up)
    cut = append.after_first(np.arange(48000, dtype=np.float32)[None], 48000, 24, 0.5)
    assert cut.shape == (1, 24000) and cut[0, 0] == 2000
    assert append.after_first(np.ones((2, 100), np.float32), 48000, 24, 0.5).shape == (2, 24000)  # sound shorter than the picture: silent after it


@pytest.mark.parametrize("how", [{"bf": "0"}, {"profile": "baseline"}])
def test_a_video_from_a_phone_or_a_camera_is_extended_too(how):
    """Their frames are stored in the order they show. A part stored as ComfyUI's are started before the video's own
    last frame, and the join was refused: Invalid argument: '<none>' returned 22."""
    src = _encode(48, 30, audio=True, more=how)
    part = append.encode_like(src, (np.full((48, 64, 3), i * 5 % 256, dtype=np.uint8) for i in range(24)), append.rate_of(src))
    for sound in (None, (np.zeros((2, 44100), dtype=np.float32), 44100)):
        out = append.append(src, part, sound)
        assert _frames(out) == 72
        assert _video_packets(out)[:48] == _video_packets(src)[:48]  # the video itself, as it was
        out.seek(0)
        with av.open(out) as c:
            shown = sorted(float(f.pts * f.time_base) for f in c.decode(video=0))
        assert max(b - a for a, b in zip(shown, shown[1:])) < 1.5 / 30  # and no frame held where they meet


def test_a_part_stored_out_of_order_still_comes_after_a_video_that_is_not():
    """A part encoded some other way than encode_like does (an older job's): later by the frame or two it takes."""
    src = _encode(48, 30, more={"bf": "0"})
    part = _encode(24, 30, start=100)  # (with frames out of order, as ComfyUI's own)
    assert _frames(append.append(src, part)) == 72
