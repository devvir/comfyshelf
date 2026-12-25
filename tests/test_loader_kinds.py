"""A model file of another kind than the workflow's loader: a checkpoint in a workflow that loads diffusion models
just works, and a template brought by one model gives way when another model is picked."""
import pytest

from app import converting
from app.anatomy import Anatomy
from app.choosing import template

GRAPH = {
    "1": {"class_type": "UNETLoader", "inputs": {"unet_name": "LTX/ltx-2-19b-dev-fp8.safetensors", "weight_dtype": "default"}},
    "2": {"class_type": "CLIPLoader", "inputs": {"clip_name": "gemma_3_12B_it.safetensors", "type": "ltxv"}},
    "3": {"class_type": "VAELoader", "inputs": {"vae_name": "ltx-2_vae.safetensors"}},
    "4": {"class_type": "CLIPTextEncode", "inputs": {"text": "a fox", "clip": ["2", 0]}},
    "5": {"class_type": "CLIPTextEncode", "inputs": {"text": "", "clip": ["2", 0]}},
    "6": {"class_type": "EmptyLatentImage", "inputs": {"width": 768, "height": 512, "batch_size": 1}},
    "7": {"class_type": "KSampler", "inputs": {"model": ["1", 0], "positive": ["4", 0], "negative": ["5", 0], "latent_image": ["6", 0],
                                               "seed": 1, "steps": 20, "cfg": 4.0, "sampler_name": "euler", "scheduler": "simple", "denoise": 1.0}},
    "8": {"class_type": "VAEDecode", "inputs": {"samples": ["7", 0], "vae": ["3", 0]}},
    "9": {"class_type": "SaveImage", "inputs": {"images": ["8", 0], "filename_prefix": "x"}},
}


def _copy():
    return {k: {"class_type": v["class_type"], "inputs": dict(v["inputs"])} for k, v in GRAPH.items()}


def test_a_checkpoint_takes_the_place_of_a_diffusion_model_s_loader():
    """An LTX checkpoint picked in New task for a workflow that loads LTX's diffusion model: loaded by a checkpoint
    loader, whose first output is the model as the other's was; the workflow's own text encoder and VAE stay."""
    g = _copy()
    Anatomy(GRAPH).set_model(g, "LTX/ltx-2-19b-dev.safetensors", "CheckpointLoaderSimple")
    assert g["1"] == {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": "LTX/ltx-2-19b-dev.safetensors"}}
    assert g["7"]["inputs"]["model"] == ["1", 0] and g["8"]["inputs"]["vae"] == ["3", 0] and g["4"]["inputs"]["clip"] == ["2", 0]


def test_a_diffusion_model_in_a_workflow_that_loads_checkpoints_is_still_refused():
    """That way the workflow would need a text encoder and VAE of its own, which it does not have."""
    g = {**_copy(), "1": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": "a.safetensors"}}}
    with pytest.raises(ValueError, match="loads checkpoint models"):
        Anatomy(g).set_model(g, "b.safetensors", "UNETLoader")


def test_a_template_brought_by_a_model_gives_way_to_the_first_when_another_is_picked(monkeypatch):
    """A checkpoint picked in a template's window brought the template made for it. Another model picked then, with
    no template of its own, stayed in the checkpoint's template, which could not load it: the error stayed, and so
    did the disabled Queue button."""
    own = {"ltx_dev.json": "LTX/ltx-2-19b-dev-fp8.safetensors", "ltx_ckpt.json": "LTX/ltxv-13b-0.9.8-dev.safetensors"}
    monkeypatch.setattr(converting, "read", lambda path: {"path": path})
    monkeypatch.setattr(converting, "own_model", lambda wf: own[wf["path"]])
    monkeypatch.setattr(converting, "made_for", lambda model, among: next((p for p, m in own.items() if m == model and (not among or p in {a["path"] for a in among})), None))
    monkeypatch.setattr(converting, "kind_of", lambda wf: "i2v")
    monkeypatch.setattr(converting, "of_kind", lambda kind, c=None: [{"path": p} for p in own])
    first = "template:ltx_dev.json"
    assert template.for_model(first, "LTX/ltxv-13b-0.9.8-dev.safetensors", first) == "template:ltx_ckpt.json"  # the checkpoint's own
    assert template.for_model("template:ltx_ckpt.json", "LTX/ltx-2-19b-distilled-fp8.safetensors", first) == first  # back to the first
    assert template.for_model(first, "LTX/ltx-2-19b-distilled-fp8.safetensors", first) == first  # the first stays the first
