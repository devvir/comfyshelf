"""engine/comfyshelf_video: a Wan part that continues the part before (the anchor first, then the last latent frames
of the part before, then padding), and parts joined with their shared frames crossfaded."""
import importlib.util
import sys
import types
from pathlib import Path

import pytest

torch = pytest.importorskip("torch")  # the nodes' tensor work: run where PyTorch is installed (not CI's server job)


@pytest.fixture
def video(monkeypatch):
    comfy = types.ModuleType("comfy")
    fmt = types.SimpleNamespace(Wan21=lambda: types.SimpleNamespace(process_out=lambda x: x + 7))  # padding: Wan's "empty" value
    comfy.latent_formats, comfy.model_management = fmt, types.SimpleNamespace(intermediate_device=lambda: "cpu")
    monkeypatch.setitem(sys.modules, "comfy", comfy)
    at = Path(__file__).resolve().parent.parent / "engine" / "comfyshelf_video"
    spec = importlib.util.spec_from_file_location("shelf_video", at / "__init__.py", submodule_search_locations=[str(at)])
    m = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, "shelf_video", m)  # (a package: its nodes import the files beside it)
    spec.loader.exec_module(m)
    return m


def test_a_part_keeps_the_anchor_and_takes_the_last_latents_of_the_part_before(video):
    anchor = {"samples": torch.full((1, 16, 1, 4, 6), 1.0)}
    before = {"samples": torch.arange(21, dtype=torch.float32).view(1, 1, 21, 1, 1).expand(1, 16, 21, 4, 6)}
    pos, neg, latent = video.ShelfWanContinue().make([["p", {"x": 1}]], [["n", {}]], anchor, 81, 1, before)
    cond = pos[0][1]["concat_latent_image"]
    assert cond.shape == (1, 16, 21, 4, 6) and latent["samples"].shape == (1, 16, 21, 4, 6)
    assert cond[0, 0, 0, 0, 0] == 1 and cond[0, 0, 1, 0, 0] == 20 and cond[0, 0, 2, 0, 0] == 7  # anchor, last latent, padding
    assert pos[0][1]["x"] == 1 and neg[0][1]["concat_mask"][0, 0, :, 0, 0].tolist() == [0.0] + [1.0] * 20
    first = video.ShelfWanContinue().make([["p", {}]], [["n", {}]], anchor, 81, 1)[0][0][1]["concat_latent_image"]
    assert first[0, 0, 1, 0, 0] == 7  # the first part: the anchor, then padding


def test_parts_are_joined_with_their_shared_frames_crossfaded(video):
    a, b = torch.zeros(10, 2, 2, 3), torch.ones(8, 2, 2, 3)
    (out,) = video.ShelfJoinVideo().join(a, b, 4)
    assert out.shape[0] == 14 and out[5, 0, 0, 0] == 0 and out[6:10, 0, 0, 0].tolist() == pytest.approx([0.2, 0.4, 0.6, 0.8]) and out[10, 0, 0, 0] == 1
    with pytest.raises(ValueError, match="same size"):
        video.ShelfJoinVideo().join(a, torch.ones(8, 3, 2, 3), 4)



def test_a_video_is_fitted_to_the_model_without_resampling_and_cropped_back_exactly(video):
    """Redraw: Wan takes sizes in steps of 16 and 4 × n + 1 frames. The edges and the last frame are repeated, never
    a frame resampled, and the redrawn video is cropped back to the video's own size and frames."""
    frames = torch.rand(10, 50, 70, 3)
    fitted, w, h, n = video.ShelfVideoFit().fit(frames, 16, 4)
    assert fitted.shape == (13, 64, 80, 3) and (w, h, n) == (70, 50, 10)
    assert torch.equal(fitted[:10, :50, :70], frames)  # the video itself, untouched
    assert torch.equal(fitted[10:, :50, :70], frames[-1:].expand(3, 50, 70, 3)) and torch.equal(fitted[:10, 50:, :70], frames[:, -1:].expand(10, 14, 70, 3))
    assert torch.equal(video.ShelfVideoCrop().crop(fitted, w, h, n)[0], frames)
    fit = torch.rand(9, 48, 64, 3)
    assert video.ShelfVideoFit().fit(fit, 16, 4)[0] is fit  # already fits: no copy


def test_all_parts_joined_at_once_are_what_joining_them_one_after_another_makes(video):
    """A long video's parts: one join for all of them (one copy of the video), the same frames as part after part."""
    parts = [torch.rand(9, 2, 2, 3), torch.rand(7, 2, 2, 3), torch.rand(8, 2, 2, 3), torch.rand(3, 2, 2, 3)]
    step = parts[0]
    for p in parts[1:]:
        (step,) = video.ShelfJoinVideo().join(step, p, 4)
    (once,) = video.ShelfJoinParts().join(4, parts[0], part_2=parts[1], part_3=parts[2], part_4=parts[3])
    assert once.shape == step.shape and torch.allclose(once, step)
    assert torch.equal(video.ShelfJoinParts().join(4, parts[0])[0], parts[0])
    with pytest.raises(ValueError, match="same size"):
        video.ShelfJoinParts().join(4, parts[0], part_2=torch.rand(5, 3, 2, 3))


def test_a_part_of_another_size_and_rate_with_sound_goes_after_the_video(video, monkeypatch, tmp_path):
    """Extend with any model (ShelfExtendVideo): a 16-frame video at 16 frames a second, and a part made at half its size
    and 24 frames a second, with sound. One file: the video's packets as they were, then a second at the video's rate."""
    import io
    av, np = pytest.importorskip("av"), pytest.importorskip("numpy")
    src = tmp_path / "v.mp4"
    with av.open(str(src), "w") as c:
        s = c.add_stream("libx264", rate=16)
        s.width, s.height, s.pix_fmt = 128, 96, "yuv420p"
        for i in range(16):
            c.mux(s.encode(av.VideoFrame.from_ndarray(np.full((96, 128, 3), 40 + i * 5, np.uint8), format="rgb24")))
        c.mux(s.encode(None))
    made = {}
    api = types.ModuleType("comfy_api.latest")
    api.InputImpl = types.SimpleNamespace(VideoFromFile=lambda f: made.setdefault("file", f))
    monkeypatch.setitem(sys.modules, "comfy_api", types.ModuleType("comfy_api"))
    monkeypatch.setitem(sys.modules, "comfy_api.latest", api)
    mm = types.SimpleNamespace(intermediate_device=lambda: "cpu", get_torch_device=lambda: "cpu")
    monkeypatch.setattr(sys.modules["comfy"], "model_management", mm)
    t = torch.arange(24000 * 25 // 24, dtype=torch.float32) / 24000
    part = types.SimpleNamespace(get_components=lambda: types.SimpleNamespace(
        images=torch.rand(1, 48, 64, 3).expand(25, 48, 64, 3), frame_rate=24, audio={"waveform": torch.sin(t * 2000)[None, None], "sample_rate": 24000}))
    whole = types.SimpleNamespace(get_stream_source=lambda: str(src))
    video.ShelfExtendVideo().go(whole, part, torch.full((1, 96, 128, 3), 0.45), 1.0)
    out = io.BytesIO(made["file"].getvalue())
    with av.open(out) as c:
        assert (c.streams.video[0].width, c.streams.video[0].height) == (128, 96) and sum(1 for _ in c.decode(video=0)) == 32
        out.seek(0)
    with av.open(out) as c:
        assert float(c.duration / av.time_base) == pytest.approx(2, abs=0.08) and c.streams.audio[0].codec.name.startswith("aac")
    with pytest.raises(ValueError, match="one frame"):
        still = types.SimpleNamespace(get_components=lambda: types.SimpleNamespace(images=torch.rand(1, 96, 128, 3), frame_rate=24, audio=None))
        video.ShelfExtendVideo().go(whole, still, torch.rand(1, 96, 128, 3), 1.0)


def test_a_part_is_brought_to_the_videos_size_a_few_frames_at_a_time_and_comes_out_the_same(video, monkeypatch):
    """A 20 second part after a 1080p video was held whole at the video's size, three times over: tens of GB, and the
    engine stopped for lack of memory. Now only a piece of it is ever that size, and the frames are what they were."""
    np = pytest.importorskip("numpy")
    mm = types.SimpleNamespace(intermediate_device=lambda: "cpu", get_torch_device=lambda: "cpu")
    monkeypatch.setattr(sys.modules["comfy"], "model_management", mm)
    resize_mod = sys.modules[video.__name__ + ".resize"] if video.__name__ + ".resize" in sys.modules else importlib.import_module(video.__name__ + ".resize")
    append_mod = importlib.import_module(video.__name__ + ".append")
    monkeypatch.setattr(append_mod, "rate_of", lambda source: 30.0)
    small, last = torch.rand(49, 24, 32, 3), torch.rand(1, 48, 64, 3)
    part = types.SimpleNamespace(get_components=lambda: types.SimpleNamespace(images=small, frame_rate=24, audio=None))
    whole = types.SimpleNamespace(get_stream_source=lambda: "v.mp4")
    # as it was made before: the whole part resized, given its colours, then the frames shown taken
    big = resize_mod.resize(small, 64, 48, "cpu", "cpu")
    (was,) = video.ShelfContinueColours().match(big, last, 1, 6, 1.0)
    shown = append_mod.at_rate(49, 24, 30)
    was = (was[torch.tensor(shown)] * 255).clamp(0, 255).byte().numpy()
    monkeypatch.setattr(resize_mod, "CHUNK_BYTES", 5 * (24 * 32 + 48 * 64) * 3 * 4)  # five frames to a piece
    sizes, real = [], resize_mod.resize
    monkeypatch.setattr(resize_mod, "resize", lambda f, *a, **k: sizes.append(f.shape[0]) or real(f, *a, **k))
    got = []
    monkeypatch.setattr(video.ShelfAppendVideo, "joined", lambda self, v, frames, sound=None: got.extend(frames) or ("joined",))
    assert video.ShelfExtendVideo().go(whole, part, last, 1.0) == ("joined",)
    assert max(sizes) <= 6 and len(got) == len(shown) == 60  # (the six measured for the colours, then five at a time)
    assert np.abs(np.stack(got).astype(int) - was.astype(int)).max() <= 1


def test_frames_in_between_are_drawn_a_stretch_at_a_time_and_are_the_ones_the_whole_part_would_give(video, monkeypatch):
    """A part made at 24 frames a second after a video at 30: four times its frames, of which the ones shown are taken.
    ComfyUI's node made all of them at once (1920 frames for 20 seconds). The join asks for a few frames' worth at a
    time, and what it takes is what the whole would have given."""
    np = pytest.importorskip("numpy")
    mm = types.SimpleNamespace(intermediate_device=lambda: "cpu", get_torch_device=lambda: "cpu")
    monkeypatch.setattr(sys.modules["comfy"], "model_management", mm)
    resize_mod, append_mod = importlib.import_module(video.__name__ + ".resize"), importlib.import_module(video.__name__ + ".append")
    monkeypatch.setattr(append_mod, "rate_of", lambda source: 30.0)
    asked = []

    class FrameInterpolate:  # (as ComfyUI's: k - 1 frames between each two, here a plain blend)
        @classmethod
        def execute(cls, model, images, k):
            asked.append(images.shape[0])
            out = [images[0]]
            for i in range(images.shape[0] - 1):
                out += [torch.lerp(images[i], images[i + 1], j / k) for j in range(1, k + 1)]
            return types.SimpleNamespace(args=(torch.stack(out),))
    extras = types.ModuleType("comfy_extras.nodes_frame_interpolation")
    extras.FrameInterpolate = FrameInterpolate
    monkeypatch.setitem(sys.modules, "comfy_extras", types.ModuleType("comfy_extras"))
    monkeypatch.setitem(sys.modules, "comfy_extras.nodes_frame_interpolation", extras)
    small, last = torch.rand(49, 48, 64, 3), torch.rand(1, 48, 64, 3)
    part = types.SimpleNamespace(get_components=lambda: types.SimpleNamespace(images=small, frame_rate=24, audio=None))
    whole = types.SimpleNamespace(get_stream_source=lambda: "v.mp4")
    every = FrameInterpolate.execute(None, small, 4).args[0]  # the whole part at four times its frames: 193 of them
    shown = append_mod.at_rate(every.shape[0], 96, 30)
    was = (every[torch.tensor(shown)] * 255).clamp(0, 255).byte().numpy()
    asked.clear()
    monkeypatch.setattr(resize_mod, "CHUNK_BYTES", 5 * 2 * 48 * 64 * 3 * 4)  # five frames to a piece
    got = []
    monkeypatch.setattr(video.ShelfAppendVideo, "joined", lambda self, v, frames, sound=None: got.extend(frames) or ("joined",))
    video.ShelfExtendVideo().go(whole, part, last, 0.0, 4, "model")
    assert len(got) == len(shown) == 60 and max(asked) <= 6  # (five shown frames lie between six of the part's own at most, of its 49)
    assert np.abs(np.stack(got).astype(int) - was.astype(int)).max() <= 1
    got.clear(), asked.clear()
    video.ShelfExtendVideo().go(whole, part, last, 0.0, 4, None)  # no model: the part's own frames, as before
    assert not asked and len(got) == len(append_mod.at_rate(49, 24, 30))
