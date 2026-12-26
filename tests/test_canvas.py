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


def test_load_audio_with_its_player():
    """The page keeps an empty value for Load Audio's player after the file and the upload button."""
    n = {"id": 9, "type": "LoadAudio", "widgets_values": ["voice.mp3", None, None]}
    assert canvas.widget_values(n, DEFS["LoadAudio"]) == {"audio": "voice.mp3"}
    n["widgets_values"] = ["voice.mp3", None]
    assert canvas.widget_values(n, DEFS["LoadAudio"]) == {"audio": "voice.mp3"}


def test_what_it_wont_guess():
    wf = default_workflow()
    next(n for n in wf["nodes"] if n["id"] == 3)["widgets_values"].append("extra")  # a pack's own widget
    with pytest.raises(CanvasError, match="values for 7 fields"):
        to_api(wf, defs)
    wf = default_workflow()
    wf["nodes"][0]["type"] = "NoSuchNode"
    with pytest.raises(CanvasError, match="The node NoSuchNode is not installed"):
        to_api(wf, defs)


def test_a_workflow_saved_before_a_node_had_its_last_fields_gets_their_defaults():
    """CreateVideo gained four optional fields (bit depth, colour space, chroma, codec), SaveVideo a format with
    choices of its own: a workflow from before has fewer values. As ComfyUI's page does, the values go to the fields
    in order and the rest keep their defaults; a value too many is still not guessed (test_what_it_wont_guess)."""
    vals = canvas.widget_values(node(1, "CreateVideo", [16]), defs("CreateVideo"))
    assert vals == {"fps": 16, "bit_depth": "auto", "color_space": "sRGB", "chroma_subsampling": "auto", "codec": "none"}
    vals = canvas.widget_values(node(2, "SaveVideo", ["video/mine", "auto", "h264"]), defs("SaveVideo"))
    assert vals["filename_prefix"] == "video/mine" and vals["format"] == "auto" and vals["format.codec"] == "h264"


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


def subgraph_workflow(mode=0):
    """The default workflow with its sampler and decoder in a subgraph (instance 10), as ComfyUI's page saves it:
    the instance's seed input is promoted (a widget on the instance, value 42), nothing wired to it."""
    wf = default_workflow()
    inner = [n for n in wf["nodes"] if n["id"] in (3, 8)]
    wf["nodes"] = [n for n in wf["nodes"] if n["id"] not in (3, 8)]
    io = lambda name, type, ids: {"id": f"00000000-0000-4000-8000-00000000000{len(name) % 10}", "name": name, "type": type, "linkIds": ids}  # noqa: E731
    sub = {"id": "aaaaaaaa-0000-4000-8000-000000000001", "version": 1, "revision": 0, "name": "Sample and decode", "state": {},
           "config": {}, "extra": {}, "groups": [], "inputNode": {"id": -10, "bounding": [0, 0, 120, 160]},
           "outputNode": {"id": -20, "bounding": [900, 0, 120, 60]},
           "inputs": [io("model", "MODEL", [11]), io("positive", "CONDITIONING", [12]), io("negative", "CONDITIONING", [13]),
                      io("latent_image", "LATENT", [14]), io("vae", "VAE", [15]), io("seed", "INT", [16])],
           "outputs": [io("IMAGE", "IMAGE", [17])], "widgets": [], "nodes": inner,
           "links": [{"id": i, "origin_id": -10, "origin_slot": s, "target_id": t, "target_slot": ts, "type": ty}
                     for i, s, t, ts, ty in ((11, 0, 3, 0, "MODEL"), (12, 1, 3, 1, "CONDITIONING"), (13, 2, 3, 2, "CONDITIONING"),
                                             (14, 3, 3, 3, "LATENT"), (15, 4, 8, 1, "VAE"), (16, 5, 3, 4, "INT"))]
           + [{"id": 7, "origin_id": 3, "origin_slot": 0, "target_id": 8, "target_slot": 0, "type": "LATENT"},
              {"id": 17, "origin_id": 8, "origin_slot": 0, "target_id": -20, "target_slot": 0, "type": "IMAGE"}]}
    ks = next(n for n in inner if n["id"] == 3)
    ks["inputs"].append({"name": "seed", "type": "INT", "widget": {"name": "seed"}, "link": 16})
    for n in inner:
        n["inputs"] = [{**i, "link": {1: 11, 4: 12, 6: 13, 2: 14, 8: 15}.get(i["link"], i["link"])} for i in n["inputs"]]
    wf["definitions"] = {"subgraphs": [sub]}
    wf["nodes"].append(node(10, sub["id"], [42], [
        {"name": "model", "type": "MODEL", "link": 1}, {"name": "positive", "type": "CONDITIONING", "link": 4},
        {"name": "negative", "type": "CONDITIONING", "link": 6}, {"name": "latent_image", "type": "LATENT", "link": 2},
        {"name": "vae", "type": "VAE", "link": 8}, {"name": "seed", "type": "INT", "widget": {"name": "seed"}, "link": None}],
        [{"name": "IMAGE", "type": "IMAGE", "links": [9]}], mode=mode))
    wf["links"] = [link(1, 4, 0, 10, 0, "MODEL"), link(2, 5, 0, 10, 3, "LATENT"), link(3, 4, 1, 6, 0, "CLIP"),
                   link(4, 6, 0, 10, 1, "CONDITIONING"), link(5, 4, 1, 7, 0, "CLIP"), link(6, 7, 0, 10, 2, "CONDITIONING"),
                   link(8, 4, 2, 10, 4, "VAE"), link(9, 10, 0, 9, 0, "IMAGE")]
    return wf


def test_subgraphs_open_up_as_the_page_runs_them():
    job = strip(to_api(subgraph_workflow(), defs, Red()))
    want = {k: v for k, v in DEFAULT_JOB.items() if k not in ("3", "8")}
    want["10:3"] = {**DEFAULT_JOB["3"], "inputs": {**DEFAULT_JOB["3"]["inputs"], "seed": 42}}
    want["10:8"] = {**DEFAULT_JOB["8"], "inputs": {"samples": ["10:3", 0], "vae": ["4", 2]}}
    want["9"] = {**DEFAULT_JOB["9"], "inputs": {"filename_prefix": "ComfyUI", "images": ["10:8", 0]}}
    assert job == want
    nested = subgraph_workflow()  # the same subgraph inside another one: ids nest
    outer = copy.deepcopy(nested)
    outer_sub = {**nested["definitions"]["subgraphs"][0], "id": "bbbbbbbb-0000-4000-8000-000000000002", "name": "Outer"}
    outer_sub["nodes"] = [{**n, "id": 20, "type": nested["definitions"]["subgraphs"][0]["id"]} for n in nested["nodes"] if n["id"] == 10]
    outer_sub["nodes"][0]["inputs"] = [{**i, "link": l} for i, l in zip(outer_sub["nodes"][0]["inputs"], (21, 22, 23, 24, 25, None))]
    outer_sub["nodes"][0]["outputs"] = [{"name": "IMAGE", "type": "IMAGE", "links": [27]}]
    outer_sub["links"] = [{"id": 20 + s + 1, "origin_id": -10, "origin_slot": s, "target_id": 20, "target_slot": s, "type": t}
                          for s, t in enumerate(("MODEL", "CONDITIONING", "CONDITIONING", "LATENT", "VAE"))] + [
        {"id": 27, "origin_id": 20, "origin_slot": 0, "target_id": -20, "target_slot": 0, "type": "IMAGE"}]
    outer["definitions"]["subgraphs"].append(outer_sub)
    next(n for n in outer["nodes"] if n["id"] == 10)["type"] = outer_sub["id"]
    job = strip(to_api(outer, defs, Red()))
    assert set(job) == {"4", "5", "6", "7", "9", "10:20:3", "10:20:8"} and job["10:20:3"]["inputs"]["seed"] == 42
    assert job["9"]["inputs"]["images"] == ["10:20:8", 0] and job["10:20:3"]["inputs"]["model"] == ["4", 0]
    # the nodes inside say which box they came from (the outermost one): the Queue names a job without a prompt by it
    full = to_api(outer, defs, Red())
    assert full["10:20:3"]["_meta"]["in"] == "Outer" and "in" not in full["4"]["_meta"]


def test_an_instance_lists_only_some_inputs():
    """The page leaves an unlinked promoted input out of the instance's inputs, so the instance's slot 5 can be the
    subgraph's input 6: a link goes to the input of that name (as in ComfyUI's Wan 2.2 speech-to-video template)."""
    wf = subgraph_workflow()
    sub = wf["definitions"]["subgraphs"][0]
    sub["inputs"].append({"id": "00000000-0000-4000-8000-0000000000aa", "name": "steps", "type": "INT", "linkIds": [18]})
    sub["links"].append({"id": 18, "origin_id": -10, "origin_slot": 6, "target_id": 3, "target_slot": 5, "type": "INT"})
    next(n for n in sub["nodes"] if n["id"] == 3)["inputs"].append({"name": "steps", "type": "INT", "widget": {"name": "steps"}, "link": 18})
    inst = next(n for n in wf["nodes"] if n["id"] == 10)
    inst["widgets_values"] = [42, 20]
    inst["inputs"] = [i for i in inst["inputs"] if i["name"] != "seed"] + [{"name": "steps", "type": "INT", "widget": {"name": "steps"}, "link": 30}]
    wf["nodes"].append(node(30, "PrimitiveInt", [33, "fixed"], outputs=[{"name": "INT", "type": "INT", "links": [30]}]))
    wf["links"].append(link(30, 30, 0, 10, 5, "INT"))
    job = to_api(wf, defs, Red())
    assert job["10:3"]["inputs"]["seed"] == 42 and job["10:3"]["inputs"]["steps"] == ["30", 0]


def test_a_muted_or_bypassed_subgraph_runs_as_one_node():
    for mode in (canvas.NEVER, canvas.BYPASS):  # bypassed: none of its inputs is an IMAGE to pass on
        job = strip(to_api(subgraph_workflow(mode=mode), defs, Red()))
        assert set(job) == {"4", "5", "6", "7", "9"} and job["9"]["inputs"] == {"filename_prefix": "ComfyUI"}


PAGE = json.loads(gzip.decompress((Path(__file__).parent / "fixtures" / "page_widgets.json.gz").read_bytes()))


def test_every_nodes_widgets_as_the_page_makes_them():
    """Each node type's widgets (those kept in a workflow file, in order; those sent in a job), as ComfyUI's
    page made them for a new node in CI (web/scripts/page-jobs.mjs), for the engine's definitions."""
    wrong = []
    for t, ws in PAGE.items():
        if t not in DEFS:
            continue
        theirs = [(name, sent) for name, kind, kept, sent in ws if kept]
        mine = [(w["name"], w["prompt"]) for w in widgets(DEFS[t])]
        if mine != theirs:
            wrong.append((t, mine, theirs))
    assert not wrong, wrong[:3]


def test_a_dynamic_combos_widgets_follow_its_choice():
    d = DEFS["ResizeImageMaskNode"]
    first = [w["name"] for w in widgets(d)]
    assert first[0] == "resize_type" and all(n.startswith("resize_type.") for n in first[1:-1])
    keys = [o["key"] for o in d["input"]["required"]["resize_type"][1]["options"]]
    other = next(k for k in keys if [w["name"] for w in widgets(d, [k])] != first)
    assert [w["name"] for w in widgets(d, [other])][0] == "resize_type"


def test_an_instances_own_values_as_the_page_keeps_them():
    """Its inputs that set a widget may be left out of its inputs (the page saves only linked ones); its values
    follow properties.proxyWidgets when it has them: "-1" its own input, else a widget of a node inside."""
    wf = subgraph_workflow()
    inst = next(n for n in wf["nodes"] if n["id"] == 10)
    inst["inputs"] = [i for i in inst["inputs"] if i["name"] != "seed"]
    assert strip(to_api(wf, defs, Red()))["10:3"]["inputs"]["seed"] == 42  # by the subgraph's widget inputs
    inst["properties"] = {"proxyWidgets": [["-1", "seed"], ["3", "steps"]]}
    inst["widgets_values"] = [77, 9]
    ks = strip(to_api(wf, defs, Red()))["10:3"]["inputs"]
    assert (ks["seed"], ks["steps"]) == (77, 9)


def test_a_shipped_template_makes_the_job_it_shows():
    """The simple template's job carries its sampling as shown (every template is checked in test_templates.py)."""
    job = to_api(json.loads((Path(__file__).parent.parent / "templates" / "Basics" / "simple_image.json").read_text()), defs)
    ks = next(n for n in job.values() if n["class_type"] == "KSampler")["inputs"]
    assert (ks["steps"], ks["cfg"], ks["sampler_name"], ks["scheduler"]) == (30, 6.0, "dpmpp_2m", "karras") and isinstance(ks["model"], list)


def test_a_list_whose_choice_adds_fields_starts_at_its_first_choice():
    """SaveVideo's format and codec (dynamic lists) laid out from a job: their first choice, never empty."""
    wf = canvas.to_workflow({"1": {"class_type": "LoadImage", "inputs": {"image": "a.png"}},
                             "2": {"class_type": "CreateVideo", "inputs": {"images": ["1", 0], "fps": 16}},
                             "3": {"class_type": "SaveVideo", "inputs": {"video": ["2", 0], "filename_prefix": "v"}}}, defs)
    save = next(n for n in wf["nodes"] if n["type"] == "SaveVideo")
    assert None not in save["widgets_values"] and save["widgets_values"][1] == "auto"


def test_a_growing_list_opens_with_a_socket_per_entry_and_runs_as_it_was():
    """ComfyMathExpression's values (values.a, values.b...): a socket each, as the page draws them, and back the same."""
    job = {"1": {"class_type": "PrimitiveFloat", "inputs": {"value": 16.0}},
           "2": {"class_type": "PrimitiveFloat", "inputs": {"value": 2.0}},
           "3": {"class_type": "ComfyMathExpression", "inputs": {"expression": "a * b", "values.a": ["1", 0], "values.b": ["2", 0]}},
           "4": {"class_type": "PreviewAny", "inputs": {"source": ["3", 0]}}}
    wf = canvas.to_workflow(job, DEFS.get)
    math = next(n for n in wf["nodes"] if n["type"] == "ComfyMathExpression")
    assert [(i["name"], i["type"], i["link"] is not None) for i in math["inputs"]] == [("values.a", "FLOAT,INT,BOOLEAN", True), ("values.b", "FLOAT,INT,BOOLEAN", True)]
    back = canvas.to_api(wf, DEFS.get)
    assert back["3"]["inputs"]["values.a"] == ["1", 0] and back["3"]["inputs"]["values.b"] == ["2", 0]


# a node of somebody else's pack, whose page code makes the field "pad" (its type is known to the pack alone)
PACK = {"name": "Pad", "python_module": "custom_nodes.pads", "output": ["STRING"], "output_name": ["STRING"],
        "input_order": {"required": ["before", "pad", "after"], "optional": ["a"]},
        "input": {"required": {"before": ["INT", {"default": 1}], "pad": ["PAD", {"default": {"x": 0.5}}], "after": ["INT", {"default": 2}]},
                  "optional": {"a": ["STRING", {"forceInput": True}]}}}


def _with_pack(name):
    return PACK if name == "Pad" else defs(name)


def test_a_field_only_its_pack_knows_keeps_its_value_and_its_place():
    """What ComfyUI's page writes for such a node: a value per field in order, and no socket for the field."""
    n = node(1, "Pad", [11, {"x": 0.1}, 22], [{"name": "a", "type": "STRING", "link": None}], [{"name": "STRING", "type": "STRING", "links": []}])
    wf = {"last_node_id": 1, "last_link_id": 0, "version": 0.4, "nodes": [n], "links": [], "groups": [], "config": {}, "extra": {}}
    job = to_api(wf, _with_pack)
    assert job["1"]["inputs"] == {"before": 11, "pad": {"x": 0.1}, "after": 22}
    back = to_workflow(job, _with_pack)["nodes"][0]
    assert back["widgets_values"] == [11, {"x": 0.1}, 22] and [i["name"] for i in back["inputs"]] == ["a"]


def test_an_input_its_file_lists_as_a_socket_is_no_field():
    n = node(1, "Pad", [11, 22, 33], [{"name": "pad", "type": "PAD", "link": None}])
    assert [w["name"] for w in canvas.laid(n, PACK)] == ["before", "after"]
    with pytest.raises(CanvasError):  # a value nobody can place is never sent to another field
        canvas.widget_values(n, PACK)


def test_a_new_node_has_a_field_for_a_type_no_node_gives():
    made = canvas.gives({**DEFS, "Pad": PACK})
    assert canvas.own_fields(PACK, made) == ["pad"] and canvas.own_fields(PACK, made | {"PAD"}) == []
    # of the nodes known here, only one asks for a type nobody gives (of a pack that is not installed): nothing could be wired to it
    assert {k for k, d in DEFS.items() if canvas.own_fields(d, made)} == {"ImpactIPAdapterApplySEGS"}
