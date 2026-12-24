"""Which loader a model file needs (app/loading.py): the one rule New task, templates, recipes, two-pass workflows
and the canvas's jobs all set files by."""
import pytest

from app import loading
from app.families import CHECKPOINT, DIFFUSION


def node(cls, **ins):
    return {"class_type": cls, "inputs": ins}


@pytest.mark.parametrize("was, file, kind, cls, inputs", [
    # a GGUF file: the GGUF loader of the node's kind, without the inputs it lacks; and back
    (node("UNETLoader", unet_name="a.safetensors", weight_dtype="fp8_e4m3fn"), "Wan-Q6_K.gguf", DIFFUSION, "UnetLoaderGGUF", {"unet_name": "Wan-Q6_K.gguf"}),
    (node("UnetLoaderGGUF", unet_name="Wan-Q6_K.gguf"), "wan_fp8.safetensors", DIFFUSION, "UNETLoader", {"unet_name": "wan_fp8.safetensors", "weight_dtype": "default"}),
    (node("CLIPLoader", clip_name="umt5.safetensors", type="wan", device="default"), "umt5-Q8_0.gguf", None, "CLIPLoaderGGUF", {"clip_name": "umt5-Q8_0.gguf", "type": "wan"}),
    # a checkpoint in a workflow that loads a diffusion model: a checkpoint loader in its place
    (node("UNETLoader", unet_name="ltx-2-fp8.safetensors", weight_dtype="default"), "ltx-2-dev.safetensors", CHECKPOINT, "CheckpointLoaderSimple", {"ckpt_name": "ltx-2-dev.safetensors"}),
    (node("UnetLoaderGGUF", unet_name="ltx-Q8.gguf"), "ltx-2-dev.safetensors", CHECKPOINT, "CheckpointLoaderSimple", {"ckpt_name": "ltx-2-dev.safetensors"}),
    # the same kind: the file alone changes
    (node("CheckpointLoaderSimple", ckpt_name="a.safetensors"), "b.safetensors", CHECKPOINT, "CheckpointLoaderSimple", {"ckpt_name": "b.safetensors"}),
    (node("UNETLoader", unet_name="a.safetensors", weight_dtype="fp8_e4m3fn"), "b.safetensors", DIFFUSION, "UNETLoader", {"unet_name": "b.safetensors", "weight_dtype": "fp8_e4m3fn"}),
])
def test_a_file_goes_into_the_loader_its_kind_needs(was, file, kind, cls, inputs):
    loading.put(was, file, kind=kind)
    assert was == {"class_type": cls, "inputs": inputs}


def test_a_diffusion_model_cannot_go_into_a_checkpoint_loader():
    """The workflow would need a text encoder and a VAE of its own."""
    with pytest.raises(loading.LoaderError, match="loads checkpoint models"):
        loading.put(node("CheckpointLoaderSimple", ckpt_name="a.safetensors"), "b.safetensors", kind=DIFFUSION)
    assert not loading.can_load("CheckpointLoaderSimple", DIFFUSION)
    assert loading.can_load("UNETLoader", CHECKPOINT) and loading.can_load("UnetLoaderGGUF", DIFFUSION)


def test_a_dual_text_encoder_loader_takes_a_gguf_file_in_either_input():
    n = node("DualCLIPLoader", clip_name1="clip_l.safetensors", clip_name2="t5.safetensors", type="flux", device="default")
    loading.put(n, "t5-Q8_0.gguf", "clip_name2")
    assert n == {"class_type": "DualCLIPLoaderGGUF", "inputs": {"clip_name1": "clip_l.safetensors", "clip_name2": "t5-Q8_0.gguf", "type": "flux"}}


def test_a_job_s_loaders_read_the_files_they_are_given():
    job = {"1": node("UNETLoader", unet_name="x.gguf", weight_dtype="default"), "2": node("UnetLoaderGGUF", unet_name="y.safetensors"),
           "3": node("KSampler", seed=1)}
    loading.ggufs(job)
    assert job["1"] == node("UnetLoaderGGUF", unet_name="x.gguf")
    assert job["2"] == node("UNETLoader", unet_name="y.safetensors", weight_dtype="default")
    assert job["3"] == node("KSampler", seed=1)
