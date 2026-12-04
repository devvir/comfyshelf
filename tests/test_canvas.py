"""Workflow files (the canvas) to jobs and back, against the engine's own node definitions
(tests/fixtures/engine_object_info.json.gz: what the pinned ComfyUI and its packs answer, from CI's log)."""
import copy
import gzip
import json
import random
from pathlib import Path

import pytest

from app import canvas
from app.canvas import CanvasError, dynamic_prompt, to_api, to_workflow, widgets

DEFS = json.loads(gzip.decompress((Path(__file__).parent / "fixtures" / "engine_object_info.json.gz").read_bytes()))
defs = DEFS.get


def node(id, type, values=None, inputs=(), outputs=(), mode=0, order=0, **extra):
    return {"id": id, "type": type, "pos": [0, 0], "size": [300, 100], "flags": {}, "order": order, "mode": mode,
            "inputs": [dict(i) for i in inputs], "outputs": [dict(o) for o in outputs], "properties": {},
            "widgets_values": values, **extra}


def link(id, a, a_slot, b, b_slot, type):
    return [id, a, a_slot, b, b_slot, type]


def default_workflow():
    """ComfyUI's default text-to-image workflow, as its page saves it."""
    return {
        "last_node_id": 9, "last_link_id": 9, "version": 0.4, "groups": [], "config": {}, "extra": {},
        "nodes": [
            node(4, "CheckpointLoaderSimple", ["sd15.safetensors"], outputs=[
                {"name": "MODEL", "type": "MODEL", "links": [1]}, {"name": "CLIP", "type": "CLIP", "links": [3, 5]},
                {"name": "VAE", "type": "VAE", "links": [8]}]),
            node(6, "CLIPTextEncode", ["a {red|blue} bottle"], [{"name": "clip", "type": "CLIP", "link": 3}],
                 [{"name": "CONDITIONING", "type": "CONDITIONING", "links": [4]}]),
            node(7, "CLIPTextEncode", ["text, watermark"], [{"name": "clip", "type": "CLIP", "link": 5}],
                 [{"name": "CONDITIONING", "type": "CONDITIONING", "links": [6]}]),
            node(5, "EmptyLatentImage", [512, 512, 1], outputs=[{"name": "LATENT", "type": "LATENT", "links": [2]}]),
            node(3, "KSampler", [156680208700286, "randomize", 20, 8, "euler", "normal", 1], [
                {"name": "model", "type": "MODEL", "link": 1}, {"name": "positive", "type": "CONDITIONING", "link": 4},
                {"name": "negative", "type": "CONDITIONING", "link": 6}, {"name": "latent_image", "type": "LATENT", "link": 2}],
                 [{"name": "LATENT", "type": "LATENT", "links": [7]}]),
            node(8, "VAEDecode", [], [{"name": "samples", "type": "LATENT", "link": 7}, {"name": "vae", "type": "VAE", "link": 8}],
                 [{"name": "IMAGE", "type": "IMAGE", "links": [9]}]),
            node(9, "SaveImage", ["ComfyUI"], [{"name": "images", "type": "IMAGE", "link": 9}]),
        ],
        "links": [link(1, 4, 0, 3, 0, "MODEL"), link(2, 5, 0, 3, 3, "LATENT"), link(3, 4, 1, 6, 0, "CLIP"),
                  link(4, 6, 0, 3, 1, "CONDITIONING"), link(5, 4, 1, 7, 0, "CLIP"), link(6, 7, 0, 3, 2, "CONDITIONING"),
                  link(7, 3, 0, 8, 0, "LATENT"), link(8, 4, 2, 8, 1, "VAE"), link(9, 8, 0, 9, 0, "IMAGE")],
    }


DEFAULT_JOB = {
    "4": {"inputs": {"ckpt_name": "sd15.safetensors"}, "class_type": "CheckpointLoaderSimple"},
    "6": {"inputs": {"text": "a red bottle", "clip": ["4", 1]}, "class_type": "CLIPTextEncode"},
    "7": {"inputs": {"text": "text, watermark", "clip": ["4", 1]}, "class_type": "CLIPTextEncode"},
    "5": {"inputs": {"width": 512, "height": 512, "batch_size": 1}, "class_type": "EmptyLatentImage"},
    "3": {"inputs": {"seed": 156680208700286, "steps": 20, "cfg": 8, "sampler_name": "euler", "scheduler": "normal", "denoise": 1,
                     "model": ["4", 0], "positive": ["6", 0], "negative": ["7", 0], "latent_image": ["5", 0]}, "class_type": "KSampler"},
    "8": {"inputs": {"samples": ["3", 0], "vae": ["4", 2]}, "class_type": "VAEDecode"},
    "9": {"inputs": {"filename_prefix": "ComfyUI", "images": ["8", 0]}, "class_type": "SaveImage"},
}


class Red(random.Random):
    def choice(self, seq):
        return seq[0]


def strip(job):
    return {k: {"inputs": v["inputs"], "class_type": v["class_type"]} for k, v in job.items()}


def test_the_default_workflow_makes_its_job():
    assert strip(to_api(default_workflow(), defs, Red())) == DEFAULT_JOB


def test_widget_order_has_the_pages_extra_widgets():
    names = lambda t: [w["name"] for w in widgets(DEFS[t])]  # noqa: E731
    assert names("KSampler") == ["seed", "control_after_generate", "steps", "cfg", "sampler_name", "scheduler", "denoise"]
    assert names("LoadImage") == ["image", "upload"]
    assert names("SaveImage") == ["filename_prefix"]


def test_wildcards_as_the_page_picks_them():
    r = Red()
    assert dynamic_prompt("a {cat|dog} on {a {red|blue} mat|grass}", r) == "a cat on a red mat"
    assert dynamic_prompt("keep \\{this\\} // a comment\nnext /* gone */line", r) == "keep {this} \nnext line"


def test_reroute_bypass_and_mute():
    wf = default_workflow()
    # a Reroute between the checkpoint's VAE and the decoder
    wf["nodes"].append(node(20, "Reroute", None, [{"name": "", "type": "*", "link": 8}], [{"name": "", "type": "VAE", "links": [20]}]))
    wf["links"][7] = link(8, 4, 2, 20, 0, "VAE")
    wf["links"].append(link(20, 20, 0, 8, 1, "VAE"))
    next(n for n in wf["nodes"] if n["id"] == 8)["inputs"][1]["link"] = 20
    job = to_api(wf, defs, Red())
    assert job["8"]["inputs"]["vae"] == ["4", 2] and "20" not in job
    # the negative prompt bypassed: its input (CLIP) can't stand in for CONDITIONING, so the sampler loses it
    copy_ = copy.deepcopy(wf)
    next(n for n in copy_["nodes"] if n["id"] == 7)["mode"] = canvas.BYPASS
    job = to_api(copy_, defs, Red())
    assert "7" not in job and "negative" not in job["3"]["inputs"]
    # a muted decoder: nothing downstream of it gets its image
    next(n for n in wf["nodes"] if n["id"] == 8)["mode"] = canvas.NEVER
    job = to_api(wf, defs, Red())
    assert "8" not in job and "images" not in job["9"]["inputs"]


def test_primitive_and_set_get():
    wf = default_workflow()
    sampler = next(n for n in wf["nodes"] if n["id"] == 3)
    sampler["inputs"].append({"name": "steps", "type": "INT", "widget": {"name": "steps"}, "link": 30})
    wf["nodes"].append(node(30, "PrimitiveNode", [33, "fixed"], outputs=[{"name": "INT", "type": "INT", "links": [30], "widget": {"name": "steps"}}]))
    wf["links"].append(link(30, 30, 0, 3, 4, "INT"))
    # the latent through a Set/Get pair
    wf["nodes"].append(node(40, "SetNode", ["latent"], [{"name": "LATENT", "type": "LATENT", "link": 2}], [{"name": "*", "type": "*", "links": []}]))
    wf["nodes"].append(node(41, "GetNode", ["latent"], outputs=[{"name": "LATENT", "type": "LATENT", "links": [41]}]))
    wf["links"][1] = link(2, 5, 0, 40, 0, "LATENT")
    wf["links"].append(link(41, 41, 0, 3, 3, "LATENT"))
    sampler["inputs"][3]["link"] = 41
    job = to_api(wf, defs, Red())
    assert job["3"]["inputs"]["steps"] == 33 and job["3"]["inputs"]["latent_image"] == ["5", 0]
    assert not {"30", "40", "41"} & set(job)


def test_what_it_wont_guess():
    wf = default_workflow()
    next(n for n in wf["nodes"] if n["id"] == 3)["widgets_values"].append("extra")  # a pack's own widget
    with pytest.raises(CanvasError, match="widget values for 7 widgets"):
        to_api(wf, defs)
    wf = default_workflow()
    wf["nodes"][0]["type"] = "NoSuchNode"
    with pytest.raises(CanvasError, match="lacks the node NoSuchNode"):
        to_api(wf, defs)


def test_a_job_back_into_a_workflow_and_out_again():
    """Laid out as a workflow, a job makes the same job again (seeds fixed, nothing lost)."""
    wf = to_workflow(DEFAULT_JOB, defs)
    assert len(wf["nodes"]) == 7 and len(wf["links"]) == 9
    xs = {n["type"]: n["pos"][0] for n in wf["nodes"]}
    assert xs["CheckpointLoaderSimple"] < xs["CLIPTextEncode"] < xs["KSampler"] < xs["VAEDecode"] < xs["SaveImage"]
    ks = next(n for n in wf["nodes"] if n["type"] == "KSampler")
    assert ks["widgets_values"][1] == "fixed"  # a job's seed stays as it was
    assert strip(to_api(wf, defs, Red())) == DEFAULT_JOB


def test_canvas_check_compares_input_by_input():
    from app.canvas_check import _diff
    wf = default_workflow()
    page = copy.deepcopy(DEFAULT_JOB)
    page["6"]["inputs"]["text"] = "a blue bottle"  # the page picked the other wildcard: not a difference
    assert _diff(to_api(wf, defs), page, wf) == []
    page["3"]["inputs"]["steps"] = 25
    assert _diff(to_api(wf, defs), page, wf) == ["KSampler (3) steps: 20 here, 25 on the page"]
