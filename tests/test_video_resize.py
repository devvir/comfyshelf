"""engine/comfyshelf_video/resize.py: a whole video resized, or upscaled with a model, a few frames at a time on the
card, the result alone kept in memory."""
import importlib.util
from pathlib import Path

import pytest

torch = pytest.importorskip("torch")
spec = importlib.util.spec_from_file_location("resize", Path(__file__).resolve().parent.parent / "engine" / "comfyshelf_video" / "resize.py")
resize = importlib.util.module_from_spec(spec)
spec.loader.exec_module(resize)


def test_the_size_asked_for():
    assert resize.target(832, 480, 2.0, 0, 1) == (1664, 960)
    assert resize.target(832, 480, 1.0, 0.88, 64) == (1280, 704)  # as ComfyUI's Scale to total pixels counts
    assert resize.target(1000, 500, 1.0, 0, 16, width=640) == (640, 320) and resize.target(1000, 500, 1.0, 0, 1, 300, 200) == (300, 200)


def test_a_piece_at_a_time_is_the_same_as_the_whole_video_at_once(monkeypatch):
    frames = torch.rand(23, 30, 40, 3)
    whole = torch.nn.functional.interpolate(frames.movedim(-1, 1), size=(45, 60), mode="bicubic", antialias=True).clamp(0, 1).movedim(1, -1)
    monkeypatch.setattr(resize, "CHUNK_BYTES", 30 * 40 * 3 * 4 * 3)  # two or three frames a piece
    out = resize.resize(frames, 60, 45, "cpu")
    assert out.shape == (23, 45, 60, 3) and torch.allclose(out, whole, atol=1e-6)
    assert resize.resize(frames, 40, 30, "cpu") is frames  # its own size: nothing done


def test_an_upscale_keeps_only_the_result_and_reaches_the_size_asked_for(monkeypatch):
    frames = torch.rand(9, 8, 10, 3)
    seen = []

    def tiled(part, model, scale):  # a 4× model: each pixel four times each way
        seen.append(part.shape[0])
        return part.repeat_interleave(scale, -1).repeat_interleave(scale, -2)

    monkeypatch.setattr(resize, "CHUNK_BYTES", 8 * 10 * 3 * 4 * 40)
    out = resize.upscale(frames, None, 4, 20, 16, "cpu", tiled)
    assert out.shape == (9, 16, 20, 3) and sum(seen) == 9 and max(seen) < 9  # in pieces, every frame once
    assert torch.allclose(out, resize.resize(frames.repeat_interleave(4, 2).repeat_interleave(4, 1), 20, 16, "cpu"), atol=1e-5)
