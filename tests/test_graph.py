"""Graphs built with the builder, and checked as ComfyUI checks them before running a job."""
import json
from pathlib import Path

from app import enhance
from app.graph import Graph, Out, check
from tests import samples

DEFS = json.loads((Path(__file__).parent / "fixtures" / "object_info.json").read_text())
DEFS["CheckpointLoaderSimple"]["input"]["required"]["ckpt_name"] = [["base.safetensors"], {}]
DEFS["KSampler"]["input"]["required"]["sampler_name"] = [["euler"], {}]
DEFS["KSampler"]["input"]["required"]["scheduler"] = [["simple"], {}]


def test_builder_wires_outputs():
    g = Graph()
    ck = g.add("CheckpointLoaderSimple", ckpt_name="base.safetensors")
    pos = g.add("CLIPTextEncode", text="a cat", clip=ck[1])
    assert g.nodes[pos.id]["inputs"]["clip"] == [ck.id, 1]
    img = g.add("VAEDecode", samples=Out("9", 0), vae=ck[2])
    g.add("CLIPTextEncode", text="unused", clip=ck[1])
    save = g.add("SaveImage", images=img, filename_prefix="x")
    kept = g.keep(save).api()
    assert set(kept) == {ck.id, img.id, save.id}  # what the output doesn't need is gone (node 9: not there)


def test_a_good_graph_passes():
    assert check(samples.graph(ckpt="base.safetensors", loras=(), sampler="euler", scheduler="simple"), DEFS.get) == []


def test_what_comfyui_would_refuse():
    g = Graph()
    ck = g.add("CheckpointLoaderSimple", ckpt_name="gone.safetensors")
    pos = g.add("CLIPTextEncode", text="x", clip=ck[0])  # a MODEL into a CLIP input
    lat = g.add("EmptyLatentImage", width=1024, height=1024, batch_size=1)
    g.add("KSampler", model=ck, positive=pos, negative=pos, latent_image=lat, seed=-1, steps=20, cfg=7.0, sampler_name="nope",
          scheduler="simple")  # no denoise
    g.add("FaceDetailer", image=Out("1", 0))
    problems = check(g.api(), DEFS.get)
    assert "Load Checkpoint" not in " ".join(problems)  # named by class (and id) when there's no title
    assert set(problems) == {
        "CheckpointLoaderSimple (1): ckpt_name gone.safetensors isn't in ComfyUI",
        "CLIPTextEncode (2): clip gets MODEL, wants CLIP",
        "KSampler (4): needs denoise",
        "KSampler (4): seed -1 is below 0",
        "KSampler (4): sampler_name can't be nope",
        "ComfyUI lacks the node FaceDetailer (ComfyUI Impact Pack)",
    }


def test_enhance_jobs_check_out(tmp_path):
    """Every enhancement the app builds is a graph ComfyUI takes."""
    from app import db, prefs
    db._local.__dict__.clear()
    db.init(tmp_path / "t.sqlite")
    prefs.forget()
    defs = dict(DEFS)
    for k in ("UltralyticsDetectorProvider", "UpscaleModelLoader"):
        defs[k] = json.loads(json.dumps(defs[k]))
    defs["UltralyticsDetectorProvider"]["input"]["required"]["model_name"] = [["bbox/face_yolov8m.pt"], {}]
    defs["UpscaleModelLoader"]["input"]["required"]["model_name"] = [["4x.pth"], {}]
    from tests.fake_comfy import FACE_DETAILER
    face = {"name": "FaceDetailer", "input": {"required": json.loads(json.dumps(FACE_DETAILER))},
            "output": ["IMAGE", "IMAGE", "IMAGE", "MASK", "DETAILER_PIPE", "IMAGE"]}
    face["input"]["required"]["sampler_name"] = [["euler"], {}]
    face["input"]["required"]["scheduler"] = [["simple"], {}]
    defs["FaceDetailer"] = face
    src = samples.graph(ckpt="base.safetensors", loras=(), sampler="euler", scheduler="simple")
    steps = {"face": {"detector": "bbox/face_yolov8m.pt"}, "textures": {"upscaler": "4x.pth", "scale": 1.5}, "upscale": {"upscaler": "4x.pth", "scale": 2.0}}
    for kind in ("face", "textures", "all", ["face", "textures", "upscale"]):
        g = enhance.build(src, kind, "in.png", (832, 1216), {"steps": steps}, {"FaceDetailer": face})
        assert check(g, defs.get) == [], kind


def test_an_inpaint_workflow_keeps_the_image_prompt_and_model():
    """Inpaint: the image's loaders, prompt and sampling; its empty latent gives way to the loaded image, masked."""
    from app import inpaint
    from tests import samples
    src = samples.graph(ckpt="juggernautXL_ragnarok.safetensors", loras=())
    g = inpaint.graph(src, "shelf-abc.png")
    by = {n["class_type"]: n for n in g.values()}
    assert "EmptyLatentImage" not in by and by["LoadImage"]["inputs"]["image"] == "shelf-abc.png"
    ks = by["KSampler"]["inputs"]
    old = next(n["inputs"] for n in src.values() if n["class_type"] == "KSampler")
    assert ks["seed"] == old["seed"] and ks["steps"] == old["steps"] and ks["denoise"] == inpaint.DENOISE
    assert g[ks["latent_image"][0]]["class_type"] == "SetLatentNoiseMask"
    assert by["CheckpointLoaderSimple"]["inputs"]["ckpt_name"] == "juggernautXL_ragnarok.safetensors"
    comp = by["ImageCompositeMasked"]["inputs"]
    assert comp["mask"] == [comp["destination"][0], 1]  # the painted mask: only that part changes


def test_a_switch_passes_on_whatever_is_wired_into_it():
    """ComfyUI's Switch (and its loops) has an output of no fixed type (COMFY_MATCHTYPE_V3): a model through it is a
    model. ComfyUI's own Krea 2 template has one before the sampler."""
    defs = {**DEFS, "ComfySwitchNode": {"input": {"required": {"switch": ["BOOLEAN", {}]}, "optional": {
        "on_false": ["COMFY_MATCHTYPE_V3", {}], "on_true": ["COMFY_MATCHTYPE_V3", {}]}}, "output": ["COMFY_MATCHTYPE_V3"]}}
    g = samples.graph(ckpt="base.safetensors", loras=(), sampler="euler", scheduler="simple")
    sampler = next(k for k, n in g.items() if n["class_type"] == "KSampler")
    g["99"] = {"class_type": "ComfySwitchNode", "inputs": {"switch": True, "on_true": g[sampler]["inputs"]["model"]}}
    g[sampler]["inputs"]["model"] = ["99", 0]
    assert check(g, defs.get) == []


def test_a_growing_list_of_inputs_counts_as_given():
    """A required input that grows (COMFY_AUTOGROW_V3, such as Math Expression's values) arrives as values.a,
    values.b...: given, not missing. ComfyUI's own Wan 2.2 templates have one."""
    defs = {**DEFS, "ComfyMathExpression": {"input": {"required": {"expression": ["STRING", {}], "values": ["COMFY_AUTOGROW_V3", {
        "template": {"input": {"required": {"value": ["FLOAT,INT,BOOLEAN", {}]}}, "names": ["a", "b"], "min": 1}}]}}, "output": ["FLOAT", "INT"]}}
    g = {"1": {"class_type": "ComfyMathExpression", "inputs": {"expression": "a + 1", "values.a": 2}}}
    assert check(g, defs.get) == []
    g["1"]["inputs"] = {"expression": "a + 1"}
    assert check(g, defs.get) == ["ComfyMathExpression (1): needs values"]


def test_what_a_packs_own_code_checks_is_left_to_comfyui():
    """ComfyUI takes a value that is not in the list when the pack fills the list on the page and checks it itself."""
    d = {"input": {"required": {"style": [["pencil"], {}], "model": [["a.safetensors"], {}], "tags": ["COMBO", {"options": ["x", "y"], "multiselect": True}]}},
         "output": [], "python_module": "custom_nodes.somebody"}
    job = lambda **v: {"1": {"class_type": "N", "inputs": {"style": "pencil", "model": "a.safetensors", "tags": {"__value__": ["x", "y"]}, **v}}}  # noqa: E731
    assert check(job(style="ink"), lambda _: d) == []
    assert check(job(model="b.safetensors"), lambda _: d)  # a model file that is not there is still said before queueing
    own = {**d, "python_module": "nodes"}
    assert check(job(), lambda _: own) == [] and check(job(style="ink"), lambda _: own)
    assert check(job(tags={"__value__": ["x", "z"]}), lambda _: own)
