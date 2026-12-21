"""A plain fp8 diffusion model is loaded at 8 bits (app/fp8.py)."""
import json
import struct

from app import fp8


def _file(path, tensors):
    head, at = {}, 0
    for name, (dtype, size) in tensors.items():
        head[name] = {"dtype": dtype, "shape": [size], "data_offsets": [at, at + size]}
        at += size
    raw = json.dumps(head).encode()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(struct.pack("<Q", len(raw)) + raw + b"\0" * at)


def test_a_plain_fp8_model_left_at_default_is_asked_for_at_8_bits(tmp_path):
    _file(tmp_path / "diffusion_models" / "Wan" / "plain.safetensors", {"a.weight": ("F8_E4M3", 4000), "a.bias": ("F32", 8)})
    _file(tmp_path / "diffusion_models" / "scaled.safetensors", {"a.weight": ("F8_E4M3", 4000), "a.scale_weight": ("F32", 4)})
    _file(tmp_path / "diffusion_models" / "half.safetensors", {"a.weight": ("F16", 4000)})
    load = lambda name, dtype="default": {"class_type": "UNETLoader", "inputs": {"unet_name": name, "weight_dtype": dtype}}  # noqa: E731
    g = {"1": load("Wan/plain.safetensors"), "2": load("scaled.safetensors"), "3": load("half.safetensors"),
         "4": load("Wan/plain.safetensors", "fp8_e4m3fn_fast"), "5": load("gone.safetensors"),
         "6": {"class_type": "KSampler", "inputs": {"model": ["1", 0]}}}
    assert fp8.keep(g, tmp_path) == ["Wan/plain.safetensors"]
    assert [g[k]["inputs"]["weight_dtype"] for k in "12345"] == ["fp8_e4m3fn", "default", "default", "fp8_e4m3fn_fast", "default"]
    assert fp8.keep(g, None) == []  # no models folder known: nothing is changed
