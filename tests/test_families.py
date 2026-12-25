"""Model families: where each workflow keeps its settings, the shelf workflows ComfyShelf creates,
and new tasks in another family with an edited prompt."""
import json
import os
import time

import pytest

from app import comfy, comfymeta, db, families, generate, scanner, shelf, workflow
from app.anatomy import Anatomy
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


def node(g, cls):
    """The id of the (one) node of a class."""
    ids = [k for k, n in g.items() if n["class_type"] == cls]
    assert len(ids) == 1, (cls, ids)
    return ids[0]


def test_every_recipe_knows_its_family_prompt_size_and_model():
    for fam in families.FAMILIES:
        names = families.recipes(fam)
        assert names and names[0] == "txt2img", fam
        for name in names:
            a = Anatomy(filled(fam, name=name))
            assert a.family == fam and a.text["positive"] and a.size and a.loader and a.latent_size(), (fam, name)
            assert "seed" in a.slots, (fam, name)
            assert families.recipe_model(fam, name), (fam, name)
    gl = Anatomy(filled("sdxl", name="txt2img-gl"))
    assert set(gl.text["positive"]) == {"g", "l"}
    assert Anatomy(filled("zimage")).text["negative"] == {} and Anatomy(filled("chroma")).text["negative"]
    assert Anatomy(filled("flux2")).text["negative"] is None  # a guider without a negative


def test_a_recipe_that_only_differs_in_settings_is_written_as_those_settings():
    """A copy of the whole workflow for each speed of a model had to be fixed as many times as there were copies."""
    from tools.recipes import variant_of
    index = families._index()["recipes"]
    raw = {f"{p.parent.name}/{p.stem}": json.loads(p.read_text()) for p in families.RECIPES.glob("*/*.json")}
    assert raw.keys() == index.keys()
    for key, g in raw.items():
        fam, name = key.split("/")
        if "of" in g:
            main = families.recipe(fam, g["of"])
            assert g.keys() == {"of", "set"} and all(at.partition(".")[2] in main[at.partition(".")[0]]["inputs"] for at in g["set"]), key
            assert variant_of(main, families.recipe(fam, name), g["of"]) == g, key
        elif name != "txt2img":
            assert variant_of(families.recipe(fam, "txt2img"), g, "txt2img") is None, f"{key} is its family's main recipe with other settings: write it as those"
    base = {n["class_type"]: n["inputs"] for n in families.recipe("flux2_klein9b", "txt2img-base").values()}
    assert (base["Flux2Scheduler"]["steps"], base["CFGGuider"]["cfg"]) == (20, 5)
    assert families.recipe("flux2_klein9b", "txt2img") != families.recipe("flux2_klein9b", "txt2img-base")


def test_family_told_by_the_text_encoder():
    def fam(t, enc, model="m.safetensors", extra=()):
        g = {"1": {"class_type": "UNETLoader", "inputs": {"unet_name": model}},
             "2": {"class_type": "CLIPLoader", "inputs": {"clip_name": enc, "type": t}},
             "3": {"class_type": "CLIPTextEncode", "inputs": {"text": "x", "clip": ["2", 0]}},
             "4": {"class_type": "EmptyLatentImage", "inputs": {"width": 512, "height": 512, "batch_size": 1}},
             "5": {"class_type": "KSampler", "inputs": {"seed": 1, "model": ["1", 0], "positive": ["3", 0], "negative": ["3", 0], "latent_image": ["4", 0]}}}
        for i, c in enumerate(extra):
            g[f"x{i}"] = {"class_type": c, "inputs": {}}
        return Anatomy(g).family
    assert [fam("flux2", e) for e in ("mistral_3_small_flux2_bf16.safetensors", "qwen_3_8b_fp8mixed.safetensors",
                                      "Qwen3-4B-Q8_0.gguf", "ministral-3-3b.safetensors")] == ["flux2", "flux2_klein9b", "flux2_klein4b", "ernie"]
    assert (fam("lumina2", "qwen_3_4b.safetensors"), fam("lumina2", "gemma_2_2b.safetensors")) == ("zimage", "lumina2")
    assert (fam("qwen_image", "qwen_2.5_vl_7b.safetensors"), fam("qwen_image", "qwen3vl_8b_int8.safetensors")) == ("qwen_image", "qwen_image2")
    assert (fam("chroma", "t5.safetensors"), fam("chroma", "t5.safetensors", extra=["ChromaRadianceOptions"])) == ("chroma", "chroma_radiance")
    assert fam("stable_diffusion", "model.fp16.safetensors", model="Pony V7/pony-v7-base.safetensors") == "auraflow"  # nothing else says it
    assert fam("stable_diffusion", "qwen_3_06b_base.safetensors") == "anima"


def test_chroma_layout():
    g = filled("chroma")
    a = Anatomy(g)
    assert {k: (g[s.node]["class_type"], s.key) for k, s in a.slots.items()} == {
        "seed": ("RandomNoise", "noise_seed"), "cfg": ("CFGGuider", "cfg"), "sampler": ("KSamplerSelect", "sampler_name"),
        "steps": ("BasicScheduler", "steps"), "scheduler": ("BasicScheduler", "scheduler"), "denoise": ("BasicScheduler", "denoise"),
        "shift": ("ModelSamplingAuraFlow", "shift")}
    m = comfymeta.parse_graph(a.graph)
    assert (m["family"], m["cfg"], m["steps"], m["scheduler"], m["shift"], m["negative"]) == ("chroma", 3.5, 26, "beta", 1.0, "blurry")
    z = comfymeta.parse_graph(filled("zimage"))
    assert z["negative"] == "" and z["prompt_hash"] == comfymeta.prompt_hash({"text": "a lighthouse at dusk"})


def test_prompts_and_sizes_in_other_encoders():
    q = filled("qwen_image2")  # one encoder node with both prompts
    enc = q[node(q, "TextEncodeQwenImage21")]["inputs"]
    assert (enc["prompt"], enc["negative_prompt"]) == ("a lighthouse at dusk", "blurry")
    n = filled("lumina2")  # NetaYume: a system prompt in front of the words
    a = Anatomy(n)
    assert a.value_of(a.text["positive"]["text"]) == "a lighthouse at dusk" and a.text["positive"]["text"].key == "string_b"
    k = workflow.build(filled("flux2_klein9b"), size=(832, 1216))  # the scheduler takes the size too
    sch = k[node(k, "Flux2Scheduler")]["inputs"]
    assert [k[sch[d][0]]["inputs"]["value"] for d in ("width", "height")] == [832, 1216]
    m = workflow.build(filled("minimax_h3"), size=(1536, 2048))  # an encoder making the latent
    assert (m[node(m, "MiniMaxH3ImageConditioning")]["inputs"]["width"], m[node(m, "MiniMaxH3ImageConditioning")]["inputs"]["height"]) == (1536, 2048)


def test_family_of_file():
    f = families.of_file
    assert (f("Chroma/whatever.safetensors"), f("Pony/x.safetensors"), f("SD1.5/y.ckpt"), f("Krea2/k.safetensors")) == ("chroma", "sdxl", "sd15", "krea2")
    assert (f("z_image_turbo_bf16.safetensors"), f("flux1-krea-dev.safetensors"), f("pixelart.safetensors")) == ("zimage", "flux", None)
    assert (f("Pony V7/x.safetensors"), f("Flux/flux-2-klein-9b-fp8.safetensors"), f("Flux.2/x.gguf"), f("Qwen/qwen_image_2.1_turbo.safetensors"),
            f("Qwen/qwen_image_2512_fp8.safetensors"), f("SDXL/animagineXL.safetensors"), f("Chroma/chroma-radiance-x0.safetensors")) == (
        "auraflow", "flux2_klein9b", "flux2", "qwen_image2", "qwen_image", "sdxl", "chroma_radiance")
    for k, fam in families.FAMILIES.items():  # each shelf folder says its own family
        assert families.match(fam.label) == k


def test_pony_and_kin_are_groups_of_their_own():
    g = families.grouped({"sdxl": ["Pony/b.safetensors", "juggernautXL.safetensors", "Illustrious/c.safetensors"], "": ["x.safetensors"],
                          "chroma": ["Chroma/a.safetensors"]}, first="chroma")
    assert [(x["key"], x["label"], x["files"]) for x in g] == [
        ("chroma", "Chroma", ["Chroma/a.safetensors"]), ("sdxl", "SDXL", ["juggernautXL.safetensors"]),
        ("sdxl:Illustrious", "Illustrious (SDXL)", ["Illustrious/c.safetensors"]), ("sdxl:Pony", "Pony (SDXL)", ["Pony/b.safetensors"]),
        ("", "Other", ["x.safetensors"])]


def test_the_workflow_meant_for_a_model_comes_first():
    from app import traits
    names, book = families.recipes("flux"), traits.Book(None)
    assert book.recipes("Flux/flux1-schnell-Q4.gguf", "flux", names)[0] == "txt2img-schnell"
    assert book.recipes("Flux/flux1-dev.safetensors", "flux", names)[0] == "txt2img"
    assert book.recipes("Klein/flux-2-klein-base-9b.safetensors", "flux2_klein9b", families.recipes("flux2_klein9b"))[0] == "txt2img-base"
    assert families.find("qwen_3_8b_fp8mixed.safetensors", ["Qwen3-8B-Q6_K.gguf", "qwen_3_4b.safetensors"]) == "Qwen3-8B-Q6_K.gguf"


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
    have = {k for k, f in fams.items() if f["models"]}
    assert have == {"sdxl", "chroma", "zimage", "flux"}
    assert sorted(p.relative_to(sh.root).as_posix() for p in sh.root.rglob("*.json")) == sorted(  # only theirs
        f"{families.label(k)}/{n}.json" for k in have for n in families.recipes(k))
    krea = fams["krea2"]  # the others: what to get
    assert krea["recipes"] == ["txt2img"] and krea["get"]["file"] == "krea2_turbo_fp8_scaled.safetensors" and krea["get"]["url"]
    assert fams["auraflow"]["note"] == "Pony V7" and fams["auraflow"]["get"]["url"]
    chroma = json.loads((sh.root / "Chroma" / "txt2img.json").read_text())
    a = Anatomy(chroma)
    assert a.model_file == "Chroma/Chroma1-HD.safetensors" and [chroma[n]["inputs"].get("lora_name") for n in a.chain if "lora_name" in chroma[n]["inputs"]] == [
        "Chroma/Hyper-Chroma-low-step-LoRA.safetensors"]  # on by default, and the one you have
    assert fams["chroma"]["ready"] and fams["chroma"]["attention"]  # the rescaled-CFG LoRA isn't downloaded
    assert next(l for l in fams["chroma"]["loras"] if l["key"] == "rescaled_cfg")["url"]
    flux = json.loads((sh.root / "Flux" / "txt2img.json").read_text())
    assert flux[node(flux, "DualCLIPLoader")]["inputs"]["clip_name2"] == "t5xxl_fp8_e4m3fn_scaled.safetensors"  # the t5 you have instead of fp16
    assert fams["sdxl"]["ready"]
    zi = {w["name"]: w for w in fams["zimage"]["workflows"]}
    assert zi["txt2img"]["models"] == 1 and zi["txt2img-aio"]["models"] == 0  # one diffusion model, no all-in-one checkpoint


def test_new_task_in_another_family(env):
    c, client, sh = env
    sdxl = c.execute("SELECT * FROM images WHERE family='sdxl' AND lora_names LIKE '%dmd2%' ORDER BY path LIMIT 1").fetchone()  # whatever the scan's order
    t = generate.template_info(c, sdxl, client, sh)
    assert t["workflow"] == "own" and t["family"] == "sdxl" and ["dmd2" in l["name"] for l in t["loras"]] == [True] and t["lora_suggested"][0]["label"] == "DMD2"
    assert [w["name"] for w in t["workflows"]] == ["own", "txt2img", "txt2img-gl"] and t["models"][0]["family"] == "sdxl"
    t = generate.template_info(c, sdxl, client, sh, model="Chroma/Chroma1-HD.safetensors")
    assert t["family"] == "chroma" and t["workflow"] == "txt2img" and t["prompt"]["negative_used"] and not t["missing"]
    w, h = t["size"]
    assert abs(w / h - 896 / 1152) < 0.02 and abs(w * h - 1024 * 1024) < 40000
    req = {"model": "Chroma/Chroma1-HD.safetensors", "workflow": "txt2img", "seed_mode": "list", "seed_spec": "5",
           "prompt": {"positive": "a lighthouse, natural language", "negative": "blurry"}, "size": t["size"], "settings": {"steps": 20},
           "loras": []}
    g = generate.plan(c, sdxl, req, client, sh)["send"][0]["graph"]
    a = Anatomy(g)
    assert a.value_of(a.text["positive"]["text"]) == "a lighthouse, natural language" and a.value_of(a.text["negative"]["text"]) == "blurry"
    assert a.latent_size() == tuple(t["size"]) and a.value("seed") == 5
    assert a.value("steps") == 20 and a.model_file == "Chroma/Chroma1-HD.safetensors" and not any("lora_name" in g[n]["inputs"] for n in a.chain)
    with pytest.raises(generate.GenError):  # not in ComfyUI
        generate.plan(c, sdxl, {**req, "loras": [{"name": "rescaled_cfg.safetensors", "strength": 1}]}, client, sh)
    # into SDXL's G/L workflow, and Z-Image (no negative)
    gl = generate.plan(c, sdxl, {**req, "model": "juggernautXL_ragnarok.safetensors", "workflow": "txt2img-gl", "loras": None, "settings": {},
                                 "prompt": {"g": "a lighthouse", "l": "dusk", "negative": "ugly"}}, client, sh)["send"][0]["graph"]
    assert (gl["6"]["inputs"]["text_g"], gl["6"]["inputs"]["text_l"], gl["7"]["inputs"]["text_g"]) == ("a lighthouse", "dusk", "ugly")
    zt = generate.template_info(c, sdxl, client, sh, model="ZImage/z_image_turbo_bf16.safetensors")
    assert zt["family"] == "zimage" and not zt["prompt"]["negative_used"] and "shift" in {s["key"] for s in zt["settings"]}
    assert generate.template_info(c, sdxl, client, sh, model="Flux/flux1-krea-dev.safetensors")["workflow"] == "txt2img-krea"  # the one for it
    # a model of another family never keeps the image's own workflow, even named without its folder
    zt = generate.template_info(c, sdxl, client, sh, model="z_image_turbo_bf16.safetensors")
    assert zt["family"] == "zimage" and zt["workflow"] != "own" and "own" not in [w["name"] for w in zt["workflows"]]


def test_own_workflow_untouched_is_a_duplicate(env):
    c, client, sh = env
    sdxl = c.execute("SELECT * FROM images WHERE family='sdxl' AND lora_names LIKE '%dmd2%' ORDER BY path LIMIT 1").fetchone()
    t = generate.template_info(c, sdxl, client, sh)
    req = {"model": t["model"], "workflow": "own", "seed_mode": "same", "prompt": {"positive": t["prompt"]["positive"], "negative": t["prompt"]["negative"]},
           "size": t["size"], "settings": {s["key"]: s["value"] for s in t["settings"]}, "loras": t["loras"]}
    assert generate.plan(c, sdxl, req, client, sh)["exist"] == [t["seed"]]
    off = generate.plan(c, sdxl, {**req, "loras": []}, client, sh)["send"][0]["graph"]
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
    g[node(g, "KSampler")]["inputs"]["steps"] = 12  # you changed it in ComfyUI and exported it over the file
    p.write_text(json.dumps(g))
    (sh.root / "Z-Image" / "portrait.json").write_text(json.dumps(g))
    (sh.root / "Z-Image" / "broken.json").write_text(json.dumps({"nodes": [], "links": []}))
    sdxl = c.execute("SELECT * FROM images WHERE family='sdxl' LIMIT 1").fetchone()
    t = generate.template_info(c, sdxl, client, sh, model="ZImage/z_image_turbo_bf16.safetensors")
    assert [w["name"] for w in t["workflows"]] == ["txt2img", "broken", "portrait", "txt2img-aio", "txt2img-base", "txt2img-nf1", "txt2img-nf2", "txt2img-nf2-lora"] and next(s for s in t["settings"] if s["key"] == "steps")["value"] == 12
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
    assert g[node(g, "UnetLoaderGGUF")]["inputs"] == {"unet_name": "Chroma/chroma_v10HDRev01-Q4_K_S.gguf"}
    t = generate.template_info(c, sdxl, client, sh, model="Z-Image/z-image-turbo-fp8-aio.safetensors")
    # the workflow made for checkpoints first; the one that loads a diffusion model takes it too (loading.py)
    assert t["workflow"] == "txt2img-aio" and next(w for w in t["workflows"] if w["name"] == "txt2img")["error"] is None
    g = generate.plan(c, sdxl, {**req, "model": "Z-Image/z-image-turbo-fp8-aio.safetensors", "workflow": "txt2img-aio"}, client, sh)["send"][0]["graph"]
    assert g[node(g, "CheckpointLoaderSimple")]["inputs"]["ckpt_name"] == "Z-Image/z-image-turbo-fp8-aio.safetensors" and node(g, "ModelSamplingAuraFlow")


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


def test_empty_model_files_are_notes_not_models(env, tmp_path):
    c, client, sh = env
    ck = tmp_path / "models" / "checkpoints"
    ck.mkdir(parents=True)
    (ck / "juggernautXL_ragnarok.safetensors").write_bytes(b"x")
    (ck / "cyberrealisticXL_v60.safetensors").touch()  # tried, deleted, kept as a note
    (tmp_path / "models" / "loras").mkdir()
    (tmp_path / "models" / "loras" / "detail_tweaker.safetensors").touch()
    client.models_dir = tmp_path / "models"
    assert "cyberrealisticXL_v60.safetensors" not in client.combo("CheckpointLoaderSimple", "ckpt_name")
    assert {"juggernautXL_ragnarok.safetensors", "sdxl_base.safetensors"} <= set(client.combo("CheckpointLoaderSimple", "ckpt_name"))  # elsewhere: kept
    assert "detail_tweaker.safetensors" not in client.options()["loras"]
    assert "cyberrealisticXL_v60.safetensors" not in shelf.models(c, client)["sdxl"]


def test_nitrofusion_two_steps(env):
    c, client, sh = env
    fake_comfy.OPTIONS["UNETLoader"]["unet_name"] += ["Z-Image/nitrofusion2_w4a8_gptq.safetensors", "Z-Image/nitrofusion2_w4a8_gptq_step1.safetensors"]
    client._cache.clear()
    assert "Z-Image/nitrofusion2_w4a8_gptq_step1.safetensors" not in shelf.models(c, client)["zimage"]  # a pass, not a model to pick
    sdxl = c.execute("SELECT * FROM images WHERE family='sdxl' LIMIT 1").fetchone()
    t = generate.template_info(c, sdxl, client, sh, model="Z-Image/nitrofusion2_w4a8_gptq.safetensors")
    assert t["workflow"] == "txt2img-nf1"  # its own, one step
    t = generate.template_info(c, sdxl, client, sh, model="Z-Image/nitrofusion2_w4a8_gptq.safetensors", workflow="txt2img-nf2")
    keys = [s["key"] for s in t["settings"]]  # a split schedule: the whole's steps and switch, then each pass's own
    assert keys[:2] == ["steps", "switch"] and "cfg@2" in keys and t["passes"] == 2 and t["seedable"] and not t["missing"]
    req = {"model": "Z-Image/nitrofusion2_w4a8_gptq.safetensors", "workflow": "txt2img-nf2", "seed_mode": "list", "seed_spec": "7", "prompt": {"positive": "x"}}
    g = generate.plan(c, sdxl, req, client, sh)["send"][0]["graph"]
    files = sorted(n["inputs"]["unet_name"] for n in g.values() if n["class_type"] == "UNETLoader")
    assert files == ["Z-Image/nitrofusion2_w4a8_gptq.safetensors", "Z-Image/nitrofusion2_w4a8_gptq_step1.safetensors"]  # its own step-1 file
    noisy = next(n["inputs"]["noise_seed"] for n in g.values() if n["class_type"] == "KSamplerAdvanced" and n["inputs"]["add_noise"] == "enable")
    assert (g[noisy[0]]["inputs"].get("seed", g[noisy[0]]["inputs"].get("value")) if isinstance(noisy, list) else noisy) == 7
    assert all(n["inputs"]["noise_seed"] == ["20", 0] for n in g.values() if n["class_type"] == "KSamplerAdvanced") and g["20"]["inputs"]["value"] == 7


def test_files_downloaded_later_into_a_subfolder_are_found(env):
    c, client, sh = env
    shelf.overview(c, client, sh)  # the Z-Image workflows get written, the NitroFusion LoRA isn't there yet
    p = sh.root / "Z-Image" / "txt2img-nf2-lora.json"
    assert "nf2-dedistill-lora.safetensors" in [m["file"] for w in shelf.overview(c, client, sh)["families"] if w["family"] == "zimage"
                                                 for x in w["workflows"] if x["name"] == "txt2img-nf2-lora" for m in x["missing"]]
    fake_comfy.OPTIONS["LoraLoaderModelOnly"]["lora_name"].append("Z-Image/nf2-dedistill-lora.safetensors")
    client._cache.clear()
    z = next(f for f in shelf.overview(c, client, sh)["families"] if f["family"] == "zimage")
    assert not next(x for x in z["workflows"] if x["name"] == "txt2img-nf2-lora")["missing"]
    assert "Z-Image/nf2-dedistill-lora.safetensors" in p.read_text()  # written into the workflow


def test_models_listed_by_alias_or_bare_name(env):
    c, client, sh = env
    db.set_alias(c, "model", "juggernautXL_ragnarok", "zz Jugger") if hasattr(db, "set_alias") else \
        c.execute("INSERT OR REPLACE INTO aliases (kind, name, alias) VALUES ('model', 'juggernautXL_ragnarok', 'zz Jugger')")
    c.commit()
    sdxl = c.execute("SELECT * FROM images WHERE family='sdxl' LIMIT 1").fetchone()
    files = next(g for g in generate.template_info(c, sdxl, client, sh)["models"] if g["family"] == "sdxl")["files"]
    assert [f["label"] for f in files] == ["cyberrealisticXL_v60", "sdxl_base", "zz Jugger"]  # what's shown, A-Z
    assert files[-1]["file"] == "juggernautXL_ragnarok.safetensors"


@pytest.mark.parametrize("url, want", [
    ("https://huggingface.co/tianweiy/DMD2", "https://huggingface.co/tianweiy/DMD2/resolve/main/x.safetensors"),
    ("https://huggingface.co/a/b/blob/main/sub/x.safetensors", "https://huggingface.co/a/b/resolve/main/sub/x.safetensors"),
    ("https://huggingface.co/a/b/resolve/main/x.safetensors", "https://huggingface.co/a/b/resolve/main/x.safetensors"),
    ("https://civitai.com/api/download/models/1", "https://civitai.com/api/download/models/1"),
    ("", None),
])
def test_a_recipe_file_s_address_is_the_file_itself(url, want):
    """The page downloads it in the app: a page of the file, or of its repository, would download a web page."""
    assert families.file_url(url, "x.safetensors") == want


def test_every_recipe_lora_can_be_downloaded_directly():
    for f in families._FAMILIES:
        for lo in f.loras:
            got = families.download(lo.artifact.file)
            if got and got["url"]:
                assert "/blob/" not in got["url"] and (not got["url"].startswith(families.HF) or "/resolve/" in got["url"]), got


def test_video_families_without_picture_recipes_are_told_by_folder_and_name():
    from app import traits
    got = {f: traits.Book(None).family(f) for f in ("LTX/ltx-2-19b-distilled.safetensors", "ltxv-13b-0.9.8.safetensors",
                                                         "hunyuan_video_t2v_720p_bf16.safetensors", "Wan/remix.safetensors")}
    assert got == {"LTX/ltx-2-19b-distilled.safetensors": ("ltx", "folder"), "ltxv-13b-0.9.8.safetensors": ("ltx", "name"),
                   "hunyuan_video_t2v_720p_bf16.safetensors": ("hunyuan_video", "name"), "Wan/remix.safetensors": ("wan", "folder")}
    assert families.label("ltx") == "LTX" and families.label("hunyuan_video") == "Hunyuan Video"


def test_a_file_in_another_precision_is_the_same_file_but_a_remix_is_not():
    """A workflow asking for one version of a text encoder uses another you have (int8 for NVFP4, a GGUF for
    safetensors). A remix with words of its own (uncensored) and a LoRA's next version are other files."""
    h3 = "qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors"
    official, remix = "qwen3vl_32b_minimax_h3_int8_convrot.safetensors", "qwen3vl_32b_minimax_h3_int8_convrot_uncensored.safetensors"
    assert families.version(h3, [remix, official]) == official
    assert families.version(h3, [remix]) is None
    assert families.present(h3, [official]) and not families.present(h3, [remix])
    assert families.version("qwen_3_8b_fp8mixed.safetensors", ["Qwen3-8B-Q4_K_M.gguf"]) == "Qwen3-8B-Q4_K_M.gguf"
    assert families.version("umt5_xxl_fp16.safetensors", ["umt5_xxl_fp8_e4m3fn_scaled.safetensors"]) == "umt5_xxl_fp8_e4m3fn_scaled.safetensors"
    assert families.version("detail_v1.safetensors", ["detail_v2.safetensors"]) is None
    assert families.form_stem(remix) == "qwen3vl_32b_minimax_h3_uncensored"


def test_two_folders_of_one_family_never_give_two_workflows_one_name(tmp_path):
    """P-H3 became MiniMax H3: a shelf made before has a folder for each, and a txt2img in both. A name is one
    workflow (New task lists them by name): the family's own keeps its name, the other says its folder."""
    import json

    from app import families
    from app.shelf import Shelf
    graph = families.recipe("minimax_h3", "txt2img")
    for folder in ("MiniMax H3", "P-H3"):
        (tmp_path / folder).mkdir()
        (tmp_path / folder / "txt2img.json").write_text(json.dumps(graph))
    found = Shelf(tmp_path).workflows("minimax_h3")
    assert [w["name"] for w in found] == ["txt2img", "txt2img (P-H3)"]
    assert found[0]["path"].endswith("MiniMax H3/txt2img.json")
