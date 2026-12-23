"""A new size for a workflow: every size on the picture's way changes with it, so nothing stretches the picture."""
from app import workflow
from app.anatomy import Anatomy


def _hires(first: str = "5", second: str = "8") -> dict:
    """A template with its sizes set: an empty latent, a first pass, an upscale of the latent, a second pass, a resize."""
    return {
        "1": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": "a.safetensors"}},
        "2": {"class_type": "CLIPTextEncode", "inputs": {"text": "a cat", "clip": ["1", 1]}},
        "3": {"class_type": "CLIPTextEncode", "inputs": {"text": "", "clip": ["1", 1]}},
        "4": {"class_type": "EmptyLatentImage", "_meta": {"title": "Size"}, "inputs": {"width": 832, "height": 1216, "batch_size": 1}},
        first: {"class_type": "KSampler", "inputs": {"model": ["1", 0], "positive": ["2", 0], "negative": ["3", 0], "latent_image": ["4", 0],
                                                     "seed": 1, "steps": 8, "cfg": 1.0, "sampler_name": "euler", "scheduler": "simple", "denoise": 1.0}},
        "6": {"class_type": "LatentUpscale", "inputs": {"samples": [first, 0], "upscale_method": "nearest-exact", "width": 1248, "height": 1824, "crop": "disabled"}},
        second: {"class_type": "KSampler", "inputs": {"model": ["1", 0], "positive": ["2", 0], "negative": ["3", 0], "latent_image": ["6", 0],
                                                      "seed": 1, "steps": 8, "cfg": 1.0, "sampler_name": "euler", "scheduler": "simple", "denoise": 0.5}},
        "9": {"class_type": "VAEDecode", "inputs": {"samples": [second, 0], "vae": ["1", 2]}},
        "10": {"class_type": "ImageScale", "inputs": {"image": ["9", 0], "upscale_method": "lanczos", "width": 1248, "height": 1824, "crop": "disabled"}},
        "11": {"class_type": "SaveImage", "inputs": {"images": ["10", 0], "filename_prefix": "x"}},
    }


def _sizes(g: dict) -> dict:
    return {nid: (g[nid]["inputs"]["width"], g[nid]["inputs"]["height"]) for nid in ("4", "6", "10")}


def test_a_new_size_changes_every_size_on_the_way_in_step():
    g = _hires()
    assert Anatomy(g).latent_size() == (832, 1216)
    assert _sizes(workflow.build(g, size=(1216, 832))) == {"4": (1216, 832), "6": (1824, 1248), "10": (1824, 1248)}


def test_the_same_when_the_size_found_is_the_upscale_of_a_second_pass():
    g = _hires(first="8", second="5")  # the second pass first by number: its upscale is the size the window shows
    assert Anatomy(g).latent_size() == (1248, 1824)
    assert _sizes(workflow.build(g, size=(1824, 1248))) == {"4": (1216, 832), "6": (1824, 1248), "10": (1824, 1248)}


def test_the_same_size_changes_nothing_and_a_side_left_at_0_stays_0():
    g = _hires()
    g["10"]["inputs"]["height"] = 0  # 0: ImageScale keeps the shape
    out = workflow.build(g, size=(832, 1216))
    assert _sizes(out) == {"4": (832, 1216), "6": (1248, 1824), "10": (1248, 0)}
    assert _sizes(workflow.build(g, size=(1216, 832)))["10"] == (1824, 0)
