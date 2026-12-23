"""engine/comfyshelf_live/video_decode.py: before a video's latent is decoded or enlarged, the card is cleared of the
other models, whole when the machine's memory can take them, else only a few times the step's estimate; a picture's
decode is left as ComfyUI does it."""
import importlib.util
import sys
import types
from pathlib import Path

GB = 2 ** 30


def _engine(monkeypatch, available_gb: float, total_gb: float = 62):
    """A stand-in ComfyUI: a 20 GB diffusion model and the VAE loaded on the card; the machine's memory as given."""
    calls = []
    vae_patcher, other = types.SimpleNamespace(model_size=lambda: 1 * GB), object()
    loaded = [types.SimpleNamespace(model=other, device="xpu", model_loaded_memory=lambda: 20 * GB),
              types.SimpleNamespace(model=vae_patcher, device="xpu", model_loaded_memory=lambda: 1 * GB)]
    mm = types.SimpleNamespace(cpu_mode=lambda: False, is_device_cpu=lambda d: d == "cpu", current_loaded_models=loaded,
                               get_total_memory=lambda d: 32 * GB, soft_empty_cache=lambda: calls.append("empty"),
                               free_memory=lambda need, dev, keep_loaded=(): calls.append(("free", need / GB, dev, [k.model for k in keep_loaded])))

    class VAE:
        device, patcher, vae_dtype = "xpu", vae_patcher, "bf16"

        def memory_used_decode(self, shape, dtype):
            return 2 * GB

        def decode(self, samples, *a, **k):
            return "decoded"

        def decode_tiled(self, samples, *a, **k):
            return "tiled"

    comfy = types.ModuleType("comfy")
    comfy.model_management, comfy.sd = mm, types.SimpleNamespace(VAE=VAE)
    psutil = types.SimpleNamespace(virtual_memory=lambda: types.SimpleNamespace(available=available_gb * GB, total=total_gb * GB))
    for name, mod in (("comfy", comfy), ("comfy.model_management", mm), ("comfy.sd", comfy.sd), ("psutil", psutil)):
        monkeypatch.setitem(sys.modules, name, mod)
    spec = importlib.util.spec_from_file_location("vd", Path(__file__).resolve().parent.parent / "engine" / "comfyshelf_live" / "video_decode.py")
    vd = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(vd)
    return vd, VAE, calls, vae_patcher, mm


def test_a_video_decode_clears_the_card_when_the_machine_can_take_its_models(monkeypatch):
    vd, VAE, calls, vae_patcher, _mm = _engine(monkeypatch, available_gb=40)
    assert vd.free_the_card_for_video_decodes()
    video, picture = types.SimpleNamespace(ndim=5, shape=(1, 16, 21, 60, 104)), types.SimpleNamespace(ndim=4)
    assert VAE().decode_tiled(video) == "tiled" and calls == [("free", 32, "xpu", [vae_patcher]), "empty"]  # all of the card, the VAE kept
    calls.clear()
    assert VAE().decode(picture) == "decoded" and calls == []  # a picture: as ComfyUI does it


def test_a_video_decode_frees_only_part_of_the_card_when_the_machine_cannot_take_its_models(monkeypatch):
    vd, VAE, calls, vae_patcher, _mm = _engine(monkeypatch, available_gb=24)  # 24 GB free, 6.2 of them kept: 20 GB do not fit
    assert vd.free_the_card_for_video_decodes()
    assert VAE().decode(types.SimpleNamespace(ndim=5, shape=(1, 16, 21, 60, 104))) == "decoded"
    assert calls == [("free", 6, "xpu", [vae_patcher]), "empty"]  # three times the decode's 2 GB, the VAE already on the card


def test_latent_upscales_clear_the_card_as_far_as_the_machine_allows(monkeypatch):
    vd, _VAE, calls, _vae, mm = _engine(monkeypatch, available_gb=40)
    upscaler = types.SimpleNamespace(load_device="xpu", model_size=lambda: 1 * GB)

    class Upsampler:
        @classmethod
        def execute(cls, samples, upscale_model, vae):
            return ("enlarged", cls)
    monkeypatch.setitem(sys.modules, "nodes", types.SimpleNamespace(NODE_CLASS_MAPPINGS={"LTXVLatentUpsampler": Upsampler}))
    assert vd.free_the_card_for_latent_upscales()
    latent = {"samples": types.SimpleNamespace(shape=(1, 128, 16, 22, 38))}
    assert Upsampler.execute(latent, upscaler, None) == ("enlarged", Upsampler)
    assert calls == [("free", 32, "xpu", []), "empty"]  # the machine can take the 20 GB model: the whole card
    calls.clear()
    monkeypatch.setitem(sys.modules, "psutil", types.SimpleNamespace(virtual_memory=lambda: types.SimpleNamespace(available=10 * GB, total=62 * GB)))
    Upsampler.execute(latent, upscaler, None)
    assert calls[0][0] == "free" and abs(calls[0][1] - (3 * 128 * 16 * 22 * 38 * 3000 / GB + 1)) < 1e-6  # three times its estimate, and its model
