"""Model families: where each workflow keeps its settings, the shelf workflows ComfyShelf creates,
and new tasks in another family with an edited prompt."""
import json
import os
import time

import pytest

from app import comfy, comfymeta, db, families, generate, scanner, shelf, workflow
from app.anatomy import Anatomy, Slot
from tests import fake_comfy
from tests.fake_comfy import FakeComfy
from tests.samples import make_demo, write_png


def filled(family, text="a lighthouse at dusk", negative="blurry", model=None, name="txt2img"):
    model = model or families.FAMILIES[family].label + "/m.safetensors"
    g = families.recipe(family, name)
    a = Anatomy(g)
    a.set(g, "model", model)
    a.set_prompt(g, "positive", {"text": text})
    if a.text["negative"]:
        a.set_prompt(g, "negative", {"text": negative})
    return g


def test_recipes_know_their_family_and_settings():
    expect = {"sd15": {"seed", "steps", "cfg", "sampler", "scheduler", "denoise"},
              "sdxl": {"seed", "steps", "cfg", "sampler", "scheduler", "denoise"},
              "flux": {"seed", "steps", "cfg", "sampler", "scheduler", "denoise", "guidance"},
              "chroma": {"seed", "steps", "cfg", "sampler", "scheduler", "denoise", "shift"},
              "zimage": {"seed", "steps", "cfg", "sampler", "scheduler", "denoise", "shift"},
              "qwen_image": {"seed", "steps", "cfg", "sampler", "scheduler", "denoise", "shift"},
              "krea2": {"seed", "steps", "cfg", "sampler", "scheduler", "denoise"}}
    for fam, f in families.FAMILIES.items():
        for name in f.recipes:
            a = Anatomy(filled(fam, name=name))
            assert a.family == fam and set(a.slots) == expect[fam], (fam, name)
            assert a.text["positive"] and a.size and a.loader
    assert Anatomy(filled("zimage")).text["negative"] == {} and Anatomy(filled("chroma")).text["negative"]
    gl = Anatomy(filled("sdxl", name="txt2img-gl"))
    assert set(gl.text["positive"]) == {"g", "l"}


def test_chroma_layout():
    a = Anatomy(filled("chroma"))
    assert {k: (s.node, s.key) for k, s in a.slots.items()} == {
        "seed": ("18", "noise_seed"), "cfg": ("17", "cfg"), "sampler": ("19", "sampler_name"), "steps": ("20", "steps"),
        "scheduler": ("20", "scheduler"), "denoise": ("20", "denoise"), "shift": ("15", "shift")}
    m = comfymeta.parse_graph(a.graph)
    assert (m["family"], m["cfg"], m["steps"], m["scheduler"], m["shift"], m["negative"]) == ("chroma", 3.5, 26, "beta", 1.0, "blurry")
    z = comfymeta.parse_graph(filled("zimage"))
    assert z["negative"] == "" and z["prompt_hash"] == comfymeta.prompt_hash({"text": "a lighthouse at dusk"})


def test_family_of_file():
    f = families.of_file
    assert (f("Chroma/whatever.safetensors"), f("Pony/x.safetensors"), f("SD1.5/y.ckpt"), f("Krea2/k.safetensors")) == ("chroma", "sdxl", "sd15", "krea2")
    assert (f("z_image_turbo_bf16.safetensors"), f("flux1-krea-dev.safetensors"), f("pixelart.safetensors")) == ("zimage", "flux", None)


def test_sdxl_size_reaches_its_encoder():
    g = filled("sdxl", name="txt2img-gl")
    out = workflow.build(g, size=(896, 1152))
    assert out["5"]["inputs"]["width"] == 896 and out["6"]["inputs"]["target_height"] == 1152


@pytest.fixture
def env(tmp_path):
    root = tmp_path / "comfyui" / "output"
    make_demo(root)
    write_png(root / "zimage_1.png", filled("zimage", text="a red bicycle", model="ZImage/z_image_turbo_bf16.safetensors"))
    old = time.time() - 3600
    for p in root.rglob("*.png"):
        os.utime(p, (old, old))
    db._local.__dict__.clear()
    db.init(tmp_path / "t.sqlite")
    scanner.scan([root], [], log=lambda *_: None)
    saved = json.loads(json.dumps(fake_comfy.OPTIONS))
    fc = FakeComfy(root, run_seconds=0.05)
    srv = fc.serve()
    yield db.connect(), comfy.Client(f"http://127.0.0.1:{srv.server_address[1]}"), shelf.Shelf(tmp_path / "comfyui" / "user" / "default" / "workflows" / "shelf")
    srv.shutdown()
    fake_comfy.OPTIONS.clear(); fake_comfy.OPTIONS.update(saved)


def test_workflows_are_created_for_families_with_models(env):
    c, client, sh = env
    o = shelf.overview(c, client, sh)
    fams = {f["family"]: f for f in o["families"]}
    assert {k for k, f in fams.items() if f["models"]} == {"sdxl", "chroma", "zimage", "flux"}
    assert sorted(p.relative_to(sh.root).as_posix() for p in sh.root.rglob("*.json")) == sorted(  # every family's, models or not
        f"{f.label}/{n}.json" for f in families.FAMILIES.values() for n in f.recipes)
    krea = json.loads((sh.root / "Krea2" / "txt2img.json").read_text())
    assert krea["10"]["inputs"]["unet_name"] == "krea2_turbo_fp8_scaled.safetensors"  # no Krea2 model yet: the template's
    chroma = json.loads((sh.root / "Chroma" / "txt2img.json").read_text())
    a = Anatomy(chroma)
    assert a.model_file == "Chroma/Chroma1-HD.safetensors" and [chroma[n]["inputs"].get("lora_name") for n in a.chain if "lora_name" in chroma[n]["inputs"]] == [
        "Chroma/Hyper-Chroma-low-step-LoRA.safetensors"]  # on by default, and the one you have
    assert fams["chroma"]["ready"] and fams["chroma"]["attention"]  # the rescaled-CFG LoRA isn't downloaded
    assert next(l for l in fams["chroma"]["loras"] if l["key"] == "rescaled_cfg")["url"]
    flux = json.loads((sh.root / "Flux" / "txt2img.json").read_text())
    assert flux["11"]["inputs"]["clip_name2"] == "t5xxl_fp8_e4m3fn_scaled.safetensors"  # the t5 you have instead of fp16
    assert fams["sdxl"]["ready"] and not fams["krea2"]["models"] and not fams["krea2"]["ready"] and not fams["krea2"]["attention"]
    zi = {w["name"]: w for w in fams["zimage"]["workflows"]}
    assert zi["txt2img"]["models"] == 1 and zi["txt2img-aio"]["models"] == 0  # one diffusion model, no all-in-one checkpoint


def test_new_task_in_another_family(env):
    c, client, sh = env
    sdxl = c.execute("SELECT * FROM images WHERE family='sdxl' LIMIT 1").fetchone()
    t = generate.template_info(c, sdxl, client, sh)
    assert t["workflow"] == "own" and t["family"] == "sdxl" and [l["key"] for l in t["loras"]] == ["dmd2"] and t["loras"][0]["on"]
    assert [w["name"] for w in t["workflows"]] == ["own", "txt2img", "txt2img-gl"] and t["models"][0]["family"] == "sdxl"
    t = generate.template_info(c, sdxl, client, sh, model="Chroma/Chroma1-HD.safetensors")
    assert t["family"] == "chroma" and t["workflow"] == "txt2img" and t["prompt"]["negative_used"] and not t["missing"]
    w, h = t["size"]
    assert abs(w / h - 896 / 1152) < 0.02 and abs(w * h - 1024 * 1024) < 40000
    req = {"model": "Chroma/Chroma1-HD.safetensors", "workflow": "txt2img", "seed_mode": "list", "seed_spec": "5",
           "prompt": {"positive": "a lighthouse, natural language", "negative": "blurry"}, "size": t["size"], "settings": {"steps": 20},
           "loras": {"hyper": False}}
    g = generate.plan(c, sdxl, req, client, sh)["send"][0]["graph"]
    a = Anatomy(g)
    assert g["6"]["inputs"]["text"] == "a lighthouse, natural language" and g["7"]["inputs"]["text"] == "blurry"
    assert (g["5"]["inputs"]["width"], g["5"]["inputs"]["height"]) == tuple(t["size"]) and g["18"]["inputs"]["noise_seed"] == 5
    assert g["20"]["inputs"]["steps"] == 20 and a.model_file == "Chroma/Chroma1-HD.safetensors" and not any("lora_name" in g[n]["inputs"] for n in a.chain)
    with pytest.raises(generate.GenError):  # not downloaded
        generate.plan(c, sdxl, {**req, "loras": {"rescaled_cfg": True}}, client, sh)
    # into SDXL's G/L workflow, and Z-Image (no negative)
    gl = generate.plan(c, sdxl, {**req, "model": "juggernautXL_ragnarok.safetensors", "workflow": "txt2img-gl", "loras": {},
                                 "prompt": {"g": "a lighthouse", "l": "dusk", "negative": "ugly"}}, client, sh)["send"][0]["graph"]
    assert (gl["6"]["inputs"]["text_g"], gl["6"]["inputs"]["text_l"], gl["7"]["inputs"]["text_g"]) == ("a lighthouse", "dusk", "ugly")
    zt = generate.template_info(c, sdxl, client, sh, model="ZImage/z_image_turbo_bf16.safetensors")
    assert zt["family"] == "zimage" and not zt["prompt"]["negative_used"] and "shift" in {s["key"] for s in zt["settings"]}


def test_own_workflow_untouched_is_a_duplicate(env):
    c, client, sh = env
    sdxl = c.execute("SELECT * FROM images WHERE family='sdxl' ORDER BY id LIMIT 1").fetchone()
    t = generate.template_info(c, sdxl, client, sh)
    req = {"model": t["model"], "workflow": "own", "seed_mode": "same", "prompt": {"positive": t["prompt"]["positive"], "negative": t["prompt"]["negative"]},
           "size": t["size"], "settings": {s["key"]: s["value"] for s in t["settings"]}, "loras": {"dmd2": True}}
    assert generate.plan(c, sdxl, req, client, sh)["exist"] == [t["seed"]]
    off = generate.plan(c, sdxl, {**req, "loras": {"dmd2": False}}, client, sh)["send"][0]["graph"]
    assert not any("dmd2" in str(n["inputs"].get("lora_name", "")) for n in off.values())


def test_missing_files_are_fixed_in_the_workflow(env):
    c, client, sh = env
    fake_comfy.OPTIONS["CLIPLoader"]["clip_name"] = ["t5xxl_fp8_e4m3fn_scaled.safetensors", "my_qwen.safetensors"]
    client._cache.clear()
    sdxl = c.execute("SELECT * FROM images WHERE family='sdxl' LIMIT 1").fetchone()
    t = generate.template_info(c, sdxl, client, sh, model="ZImage/z_image_turbo_bf16.safetensors")
    assert [m["file"] for m in t["missing"]] == ["qwen_3_4b.safetensors"] and t["missing"][0]["url"]
    req = {"model": "ZImage/z_image_turbo_bf16.safetensors", "workflow": "txt2img", "seed_mode": "list", "seed_spec": "1", "prompt": {"positive": "x"}}
    with pytest.raises(generate.GenError):
        generate.plan(c, sdxl, req, client, sh)
    m = t["missing"][0]
    shelf.fix_file(sh, "zimage", "txt2img", m["node"], m["key"], "my_qwen.safetensors")
    g = generate.plan(c, sdxl, req, client, sh)["send"][0]["graph"]
    assert g[m["node"]]["inputs"]["clip_name"] == "my_qwen.safetensors"


def test_edited_workflow_is_used(env):
    c, client, sh = env
    shelf.overview(c, client, sh)
    p = sh.root / "Z-Image" / "txt2img.json"
    g = json.loads(p.read_text())
    g["3"]["inputs"]["steps"] = 12  # you changed it in ComfyUI and exported it over the file
    p.write_text(json.dumps(g))
    (sh.root / "Z-Image" / "portrait.json").write_text(json.dumps(g))
    (sh.root / "Z-Image" / "broken.json").write_text(json.dumps({"nodes": [], "links": []}))
    sdxl = c.execute("SELECT * FROM images WHERE family='sdxl' LIMIT 1").fetchone()
    t = generate.template_info(c, sdxl, client, sh, model="ZImage/z_image_turbo_bf16.safetensors")
    assert [w["name"] for w in t["workflows"]] == ["txt2img", "broken", "portrait", "txt2img-aio"] and next(s for s in t["settings"] if s["key"] == "steps")["value"] == 12
    assert next(w for w in t["workflows"] if w["name"] == "txt2img-aio")["error"] == "for checkpoints"
    assert "export it as API" in next(w for w in t["workflows"] if w["name"] == "broken")["error"]


def test_gguf_models_and_all_in_one_checkpoints(env):
    c, client, sh = env
    fake_comfy.OPTIONS["UnetLoaderGGUF"] = {"unet_name": ["Chroma/chroma_v10HDRev01-Q4_K_S.gguf", "Flux.1/flux1-schnell-Q4_K_S.gguf"]}
    fake_comfy.OPTIONS["CheckpointLoaderSimple"]["ckpt_name"].append("Z-Image/z-image-turbo-fp8-aio.safetensors")
    client._cache.clear()
    m = shelf.models(c, client)
    assert "Chroma/chroma_v10HDRev01-Q4_K_S.gguf" in m["chroma"] and "Flux.1/flux1-schnell-Q4_K_S.gguf" in m["flux"]
    assert "Z-Image/z-image-turbo-fp8-aio.safetensors" in m["zimage"]
    sdxl = c.execute("SELECT * FROM images WHERE family='sdxl' LIMIT 1").fetchone()
    req = {"model": "Chroma/chroma_v10HDRev01-Q4_K_S.gguf", "seed_mode": "list", "seed_spec": "3", "prompt": {"positive": "x", "negative": ""}}
    g = generate.plan(c, sdxl, req, client, sh)["send"][0]["graph"]
    assert g["10"] == {"class_type": "UnetLoaderGGUF", "inputs": {"unet_name": "Chroma/chroma_v10HDRev01-Q4_K_S.gguf"}}
    t = generate.template_info(c, sdxl, client, sh, model="Z-Image/z-image-turbo-fp8-aio.safetensors")
    assert t["workflow"] == "txt2img-aio" and next(w for w in t["workflows"] if w["name"] == "txt2img")["error"] == "for diffusion models"
    g = generate.plan(c, sdxl, {**req, "model": "Z-Image/z-image-turbo-fp8-aio.safetensors", "workflow": "txt2img-aio"}, client, sh)["send"][0]["graph"]
    assert g["4"]["inputs"]["ckpt_name"] == "Z-Image/z-image-turbo-fp8-aio.safetensors" and g["15"]["class_type"] == "ModelSamplingAuraFlow"


def test_open_a_workflow_file(env):
    c, client, sh = env
    shelf.overview(c, client, sh)
    mine = sh.root.parent / "experiments"
    mine.mkdir()
    (mine / "chroma-fancy.json").write_text(json.dumps(filled("chroma", model="Chroma/Chroma1-HD.safetensors")))
    (mine / "editor.json").write_text(json.dumps({"nodes": [], "links": []}))
    files = {f["path"]: f for f in shelf.user_workflows(sh)}
    assert files["experiments/chroma-fancy.json"]["family"] == "chroma" and "API" in files["experiments/editor.json"]["error"]
    sdxl = c.execute("SELECT * FROM images WHERE family='sdxl' LIMIT 1").fetchone()
    t = generate.template_info(c, sdxl, client, sh, model="Chroma/Chroma1-HD.safetensors", workflow="file:experiments/chroma-fancy.json")
    assert t["workflow"] == "file:experiments/chroma-fancy.json" and not t["problem"]
    t = generate.template_info(c, sdxl, client, sh, model="juggernautXL_ragnarok.safetensors", workflow="file:experiments/chroma-fancy.json")
    assert "is for Chroma" in t["problem"]  # wrong family: blocked
    assert generate.template_info(c, sdxl, client, sh, workflow="file:../../../etc/passwd.json")["problem"]
    assert shelf.add_to_shelf(sh, "experiments/chroma-fancy.json", "chroma") == "chroma-fancy"
    assert (sh.root / "Chroma" / "chroma-fancy.json").exists()
