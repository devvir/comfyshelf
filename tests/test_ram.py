"""What a job takes of the machine's memory, worked out from its model files (app/ram.py)."""
import json
import struct

from app import ram


def _safetensors(path, keys: dict[str, str], size: int):
    head = {k: {"dtype": d, "shape": [1], "data_offsets": [0, 1]} for k, d in keys.items()}
    raw = json.dumps(head).encode()
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "wb") as f:
        f.write(struct.pack("<Q", len(raw)) + raw)
        f.truncate(size)
    return path


def test_a_copied_file_counts_in_full_and_a_mapped_one_not_at_all(tmp_path):
    """Two files of the same model differ by what ComfyUI does with them: a plain fp8 file is copied into the
    engine's memory, a scaled one (or a GGUF file) is read through the system's cache. A text encoder is the
    engine's own either way."""
    mb = 2 ** 20
    plain = [_safetensors(tmp_path / "diffusion_models" / f"remix_{x}.safetensors", {"blocks.0.weight": "F8_E4M3"}, 14 * mb) for x in ("high", "low")]
    scaled = [_safetensors(tmp_path / "diffusion_models" / "Wan" / f"wan_{x}_fp8_scaled.safetensors", {"blocks.0.weight": "F8_E4M3", "blocks.0.scale_weight": "F32"}, 14 * mb) for x in ("high", "low")]
    quant = _safetensors(tmp_path / "diffusion_models" / "new.safetensors", {"blocks.0.weight": "F8_E4M3", "blocks.0.comfy_quant": "U8"}, 14 * mb)
    gguf = tmp_path / "unet" / "remix-high-Q6_K.gguf"
    gguf.parent.mkdir()
    gguf.write_bytes(b"GGUF" + bytes(12 * mb))
    text = _safetensors(tmp_path / "text_encoders" / "umt5_xxl_fp8_scaled.safetensors", {"w": "F8_E4M3", "scale_weight": "F32"}, 7 * mb)
    vae = _safetensors(tmp_path / "vae" / "wan_2.1_vae.safetensors", {"w": "F32"}, 1 * mb)
    assert not ram.mapped(plain[0]) and ram.mapped(scaled[0]) and ram.mapped(quant) and ram.mapped(gguf)
    idle = ram.IDLE + ram.WORK
    assert ram.estimate([*plain, text, vae]) == idle + (14 + 14 + 7 + 1) * mb  # both models, the text encoder, the VAE
    assert ram.estimate([*scaled, text, vae]) == idle + (7 + 1) * mb  # the same model in the scaled layout: 28 fewer
    assert ram.estimate([gguf, text]) == idle + 7 * mb
    assert ram.estimate([plain[0], None]) is None and ram.estimate([]) is None  # a file not found: nothing is said
