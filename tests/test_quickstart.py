"""app/quickstart.py: a video's table moved to its front, so a browser plays it from the first bytes."""
import av
import numpy as np

from app import media, quickstart


def video(at, sound=False, told=None):
    """One as an engine writes it: the table at the end, the prompt in its metadata."""
    with av.open(str(at), "w", options={"movflags": "use_metadata_tags"}) as c:
        c.metadata.update(told or {"prompt": '{"3": {"class_type": "KSampler"}}', "workflow": "{}"})
        s = c.add_stream("libx264", rate=16)
        s.width, s.height, s.pix_fmt = 64, 48, "yuv420p"
        a = c.add_stream("aac", rate=44100) if sound else None
        for k in range(24):
            c.mux(s.encode(av.VideoFrame.from_ndarray(np.full((48, 64, 3), k * 10, np.uint8), format="rgb24")))
        c.mux(s.encode(None))
        if a:
            f = av.AudioFrame.from_ndarray(np.zeros((1, 44100), np.float32), format="fltp", layout="mono")
            f.sample_rate = 44100
            c.mux(a.encode(f))
            c.mux(a.encode(None))
    return at


def frames(p):
    with av.open(str(p)) as c:
        return [f.to_ndarray(format="rgb24").mean() for f in c.decode(video=0)], bool(c.streams.audio), dict(c.metadata)


def test_a_video_from_an_engine_is_made_to_start_at_once_and_stays_the_same_video(tmp_path):
    p = video(tmp_path / "a.mp4", sound=True)
    before = frames(p)
    assert not quickstart.ready(p)
    assert quickstart.make(p) is True and quickstart.ready(p)
    assert frames(p) == before                      # every frame, its sound, the prompt and the workflow
    assert media.info(p)[0].get("prompt") == before[2]["prompt"]
    assert quickstart.make(p) is False               # nothing left to do
    assert not list(tmp_path.glob(".*"))             # and nothing left behind


def test_what_is_not_such_a_video_is_left_alone(tmp_path):
    png = tmp_path / "a.png"
    png.write_bytes(b"\\x89PNG\\r\\n\\x1a\\n" + b"0" * 64)
    cut = tmp_path / "cut.mp4"
    cut.write_bytes(video(tmp_path / "b.mp4").read_bytes()[:300])  # one cut short: nothing to read a table from
    was = cut.read_bytes()
    assert quickstart.ready(png) and quickstart.make(png) is False
    assert quickstart.make(cut) is False and cut.read_bytes() == was
    assert quickstart.make(tmp_path / "gone.mp4") is False
