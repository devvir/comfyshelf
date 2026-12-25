"""What a model file costs before it is used (app/costs.py), and the lighter version offered in its place."""
import json
import struct

import pytest

from app import costs, dispatch, engines, forecast, jobqueue
from tests.test_queue import two  # noqa: F401

GB = 2 ** 30


def model(path, gb, scaled=False):
    """A model file of this size that takes no room (the weights are a hole)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    head = json.dumps({"x.weight": {"dtype": "F16", "shape": [1], "data_offsets": [0, 2]}, **({"scaled_fp8": {"dtype": "F8_E4M3", "shape": [0], "data_offsets": [2, 2]}} if scaled else {})}).encode()
    with open(path, "wb") as f:
        f.write(struct.pack("<Q", len(head)) + head)
        f.truncate(gb * GB)
    return path


@pytest.fixture
def here(two, monkeypatch, tmp_path):  # noqa: F811
    c, _, all_ = two
    monkeypatch.setattr(engines, "machine", all_)
    monkeypatch.setattr(jobqueue, "_memory", lambda policy_margin=0.0: dispatch.Memory(free=60 * GB, total=64 * GB))
    monkeypatch.setattr(jobqueue, "_files", {})
    for e in all_:
        e.total = 32 * GB
    return c, tmp_path


def wan(*files):
    return {str(i): {"class_type": "UNETLoader", "inputs": {"unet_name": f}} for i, f in enumerate(files)}


def test_a_file_copied_into_memory_is_named_with_the_version_here_that_is_not(here):
    c, root = here
    unet = root / "diffusion_models"
    model(unet / "Wan/wan2.2_i2v_high_noise_14B_fp16.safetensors", 27)
    model(unet / "Wan/wan2.2_i2v_low_noise_14B_fp16.safetensors", 27)
    model(unet / "Wan/wan2.2_i2v_high_noise_14B_fp8_scaled.safetensors", 14, scaled=True)
    model(unet / "Wan/wan2.2_i2v_low_noise_14B_fp8_scaled.safetensors", 14, scaled=True)
    model(unet / "Wan/another_model_fp8_scaled.safetensors", 14, scaled=True)
    have = [str(p.relative_to(unet)) for p in unet.rglob("*.safetensors")]
    job = wan("Wan/wan2.2_i2v_high_noise_14B_fp16.safetensors", "Wan/wan2.2_i2v_low_noise_14B_fp16.safetensors")
    said = forecast.of(c, job, root, have)
    assert said["use"] == {"Wan/wan2.2_i2v_high_noise_14B_fp16.safetensors": "Wan/wan2.2_i2v_high_noise_14B_fp8_scaled.safetensors",
                           "Wan/wan2.2_i2v_low_noise_14B_fp16.safetensors": "Wan/wan2.2_i2v_low_noise_14B_fp8_scaled.safetensors"}
    assert "takes 27 GB, because files in its format are copied into memory." in said["text"] and "_fp8_scaled.safetensors takes 27 GB less." in said["text"]
    assert forecast.of(c, wan(*said["use"].values()), root, have) is None  # nothing left to say of the lighter ones
    assert forecast.of(c, job, root, [])["use"] == {}  # none the engine has: none offered


def test_a_file_too_large_for_the_card_is_marked_and_one_that_fits_is_not(here):
    c, root = here
    big, small = model(root / "diffusion_models/x_fp16.safetensors", 40), model(root / "diffusion_models/x_Q4.gguf", 12)
    assert (costs.ram_of(big), costs.ram_of(small)) == (40 * GB, 0)
    text, heavy = forecast.of_file(costs.card(big), costs.ram_of(big))
    assert heavy and text.startswith("This model needs about 41 GB of card memory, and the largest card has 32 GB.")
    text, heavy = forecast.of_file(costs.card(small), costs.ram_of(small))
    assert not heavy and "13 GB of card memory" in text and "takes no memory of its own" in text
    encoder = model(root / "text_encoders/t5_scaled.safetensors", 6, scaled=True)
    assert costs.ram_of(encoder) == 6 * GB  # it leaves the card for the machine's memory, whatever its format


def test_nothing_is_marked_where_no_card_is_known(here, monkeypatch):
    monkeypatch.setattr(engines, "machine", None)
    monkeypatch.setattr(jobqueue, "_memory", lambda policy_margin=0.0: None)
    assert forecast.of_file(90 * GB, 90 * GB)[1] is False


def test_a_listed_file_too_heavy_here_names_the_best_listed_version_that_is_not(here):
    from app.routes.explore import _costed
    file = lambda name, gb, folder="diffusion_models/Wan": {"name": name, "size": gb * GB, "folder": folder}  # noqa: E731
    m = _costed({"versions": [{"files": [file("wan-14b-fp16.safetensors", 56), file("wan-14b-Q8_0.gguf", 15)]}, {"files": [file("wan-14b-Q4_K_M.gguf", 9), file("style.safetensors", 60, "loras")]}]})
    fp16, q8, q4, lora = [f for v in m["versions"] for f in v["files"]]
    assert fp16["heavy"] and fp16["cost"].endswith("wan-14b-Q8_0.gguf takes less.")
    assert not q8["heavy"] and not q4["heavy"] and "cost" not in lora
