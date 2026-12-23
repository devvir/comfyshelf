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
    spec = importlib.util.spec_from_file_location("video", Path(__file__).resolve().parent.parent / "engine" / "comfyshelf_video" / "__init__.py")
    m = importlib.util.module_from_spec(spec)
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

