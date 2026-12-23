"""engine/comfyshelf_live/video_decode.py: before a video's latent is decoded, every model but the VAE leaves the
card; a picture's decode is left as ComfyUI does it."""
import importlib.util
import sys
import types
from pathlib import Path


def test_a_video_decode_frees_the_card_of_every_other_model(monkeypatch):
    calls = []
    vae_patcher, other = object(), object()
    loaded = [types.SimpleNamespace(model=other), types.SimpleNamespace(model=vae_patcher)]
    mm = types.SimpleNamespace(cpu_mode=lambda: False, is_device_cpu=lambda d: d == "cpu", current_loaded_models=loaded,
                               get_total_memory=lambda d: 32, soft_empty_cache=lambda: calls.append("empty"),
                               free_memory=lambda need, dev, keep_loaded=(): calls.append(("free", need, dev, [k.model for k in keep_loaded])))

    class VAE:
        device, patcher = "xpu", vae_patcher

        def decode(self, samples, *a, **k):
            return "decoded"

        def decode_tiled(self, samples, *a, **k):
            return "tiled"

    comfy = types.ModuleType("comfy")
    comfy.model_management, comfy.sd = mm, types.SimpleNamespace(VAE=VAE)
    for name, mod in (("comfy", comfy), ("comfy.model_management", mm), ("comfy.sd", comfy.sd)):
        monkeypatch.setitem(sys.modules, name, mod)
    spec = importlib.util.spec_from_file_location("vd", Path(__file__).resolve().parent.parent / "engine" / "comfyshelf_live" / "video_decode.py")
    vd = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(vd)
    assert vd.free_the_card_for_video_decodes()
    video, picture = types.SimpleNamespace(ndim=5), types.SimpleNamespace(ndim=4)
    assert VAE().decode_tiled(video) == "tiled" and calls == [("free", 32, "xpu", [vae_patcher]), "empty"]  # all of the card, the VAE kept
    calls.clear()
    assert VAE().decode(picture) == "decoded" and calls == []  # a picture: as ComfyUI does it
