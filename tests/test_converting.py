"""Convert to video: the templates that make a video from one picture, and New task with one of them."""
import json

import pytest
from pathlib import Path

from app import converting, db, generate, jobqueue, prefs
from tests.test_generate import _template, env  # noqa: F401 - the fixture

ROOT = Path(__file__).resolve().parent.parent / "templates"


def test_the_templates_that_make_a_video_from_one_picture_are_found_by_their_nodes():
    found = {c["path"]: c for c in converting.candidates()}
    assert "local:shelf/Video/wan22_image_to_video.json" in found and "local:shelf/Video/wan22_story_3_parts.json" in found
    assert not any("extend" in p or "fix_identity" in p or "slower" in p for p in found)  # a video in: not from a picture
    assert not any("/Basics/" in p for p in found)  # pictures out
    # one that needs a sound file too is not offered: New task has no place for the file, and its job failed on the
    # engine with the template's example name ("Invalid audio file: example.mp3")
    assert not any(x in p for p in found for x in ("ltx23_voice", "ltx23_image_and_sound", "wan22_sound_to_video", "wan21_talking_picture"))
    assert "local:shelf/Video/ltx23_image_to_video.json" in found  # LTX makes the sound itself: no file asked for
    try:
        converting.read("local:shelf/Video/ltx23_voice.json")
        raise AssertionError("read a template that needs a sound")
    except ValueError as e:
        assert str(e).startswith("This template needs a sound file as well as the picture.")
    first = found["local:shelf/Video/wan22_image_to_video.json"]
    assert first["title"] and first["description"]
    for e in prefs.default("convert.menu.entries"):  # every entry shipped is one of them
        assert e["path"] in found and e["name"] and e["description"]
    assert converting.makes_video_from_a_picture({"1": {"class_type": "LoadImage"}, "2": {"class_type": "SaveVideo"}})
    assert not converting.makes_video_from_a_picture({"1": {"class_type": "LoadImage"}, "2": {"class_type": "LoadImage"}, "3": {"class_type": "SaveVideo"}})


def _has_wan(monkeypatch, folder: str = ""):
    """An engine that has Wan 2.2's files (the test engine has none). folder: the subfolder they are in."""
    monkeypatch.setattr(generate.shelf_mod, "missing", lambda client, graph: [])
    monkeypatch.setattr(generate.graph_mod, "check", lambda graph, node: [])
    have = generate.shelf_mod.model_files
    monkeypatch.setattr(generate.shelf_mod, "model_files", lambda client: {**have(client), **{
        f"{folder}wan2.2_i2v_{k}_noise_14B_fp8_scaled.safetensors": ("UNETLoader", "unet_name", "diffusion") for k in ("high", "low")}})


def test_a_templates_model_in_a_folder_of_its_own_is_found_not_missing(env, monkeypatch):  # noqa: F811
    """The template names its model as downloaded (no folder); yours is in diffusion_models/Wan, or a folder you
    made: found by its name, and that file is the one the job loads."""
    root, fc, client = env
    name = converting.TEMPLATE + "local:shelf/Video/wan22_image_to_video.json"
    for folder in ("Wan/", "my own/Wan 2.2/"):
        _has_wan(monkeypatch, folder)
        info = generate.template_info(db.connect(), _template(), client, workflow=name)
        assert not info["missing"] and info["model"] == f"{folder}wan2.2_i2v_high_noise_14B_fp8_scaled.safetensors", info["missing"]
        monkeypatch.undo()


def test_new_task_with_a_template_puts_each_picture_in_its_picture_input(env, monkeypatch):  # noqa: F811
    root, fc, client = env
    info0 = generate.template_info(db.connect(), _template(), client, workflow=converting.TEMPLATE + "local:shelf/Video/wan22_image_to_video.json")
    gone = {m["file"]: m for m in info0["missing"]}  # this engine has none of Wan's files: the window offers them, the model too
    assert "wan2.2_i2v_high_noise_14B_fp8_scaled.safetensors" in gone and all(m["url"] for m in gone.values())
    _has_wan(monkeypatch)
    c, row = db.connect(), _template()
    name = converting.TEMPLATE + "local:shelf/Video/wan22_image_to_video.json"
    info = generate.template_info(c, row, client, workflow=name)
    assert info["workflow"] == name and info["family"] == "wan" and not info["problem"]
    assert info["kind"] == "i2v" and info["origin"] == name and {g["family"] for g in info["models"]} == {"wan"}  # its family's models only
    # the picture's prompt is tags (SDXL), which Wan does not read: the field starts empty, the tags beside it
    assert info["prompt"]["positive"] == "" and info["prompt"]["starts_empty"] and info["prompt"]["from_image"] == row["positive"]
    # the negative is the template's own: one written for the picture's model (SDXL tags) means nothing to Wan
    from tools.template_specs._parts import WAN_NEGATIVE, WAN_NEGATIVE_ZH
    assert row["negative"] and info["prompt"]["negative"] in (WAN_NEGATIVE, WAN_NEGATIVE_ZH)
    assert info["seedable"] and info["prompt_label"] is None  # an ordinary prompt
    story = converting.TEMPLATE + "local:shelf/Video/wan22_story_3_parts.json"
    s = generate.template_info(c, row, client, workflow=story)
    assert s["prompt_label"] == "Your words" and not s["prompt_names"]  # one text: the prompt helper writes each part's prompt from it
    g = generate.plan(c, row, {"workflow": story, "seed_mode": "list", "seed_spec": "1", "prompt": {"positive": "She waves, then runs."}}, client)["send"][0]["graph"]
    assert any(n["_meta"]["title"] == "Your words" and n["inputs"]["value"] == "She waves, then runs." for n in g.values() if "_meta" in n)
    p = generate.plan(c, row, {"workflow": name, "seed_mode": "list", "seed_spec": "1, 2", "prompt": {"positive": "She waves."}}, client)
    assert len(p["send"]) == 2 and p["upload"][1].startswith("shelf-")
    graph = p["send"][0]["graph"]
    assert [n["inputs"]["image"] for n in graph.values() if n["class_type"] == "LoadImage"] == [p["upload"][1]]
    assert any(n["class_type"] == "CLIPTextEncode" and n["inputs"].get("text") == "She waves." for n in graph.values())
    sent = generate.submit(c, row, {"workflow": name, "seed_mode": "list", "seed_spec": "3", "prompt": {"positive": "She waves."}}, client)
    assert sent["sent"] == 1 and p["upload"][1] not in fc.uploads  # queueing is a put: the engine is asked nothing
    job = c.execute("SELECT * FROM queue WHERE id = ?", (sent["prompt_ids"][0],)).fetchone()
    assert json.loads(job["inputs"]) == [[p["upload"][0], p["upload"][1]]]
    jobqueue.hand_in(c, job, client)  # the queue's worker, handing the job over: its picture goes with it
    assert p["upload"][1] in fc.uploads
    video = c.execute("SELECT * FROM images WHERE path LIKE '%.mp4' LIMIT 1").fetchone()
    if video:  # a video is no picture to convert
        assert generate.template_info(c, video, client, workflow=name)["problem"] == "This template works on pictures."


def test_a_long_video_is_made_in_the_parts_chosen_each_with_its_own_prompt(env, monkeypatch):  # noqa: F811
    """A template made in parts the user chooses (Wan + SVI): New task offers the number, and the workflow is built
    again with that many parts, each with its prompt in the window and each continuing the one before."""
    root, fc, client = env
    _has_wan(monkeypatch)
    c, row = db.connect(), _template()
    base = converting.TEMPLATE + "local:shelf/Video/wan22_long_video_svi.json"
    four = generate.template_info(c, row, client, workflow=base)
    assert (four["parts"]["value"], four["parts"]["min"], four["parts"]["max"]) == (4, 1, 24) and len(four["prompt_names"]) == 4
    seven = generate.template_info(c, row, client, workflow=f"{base}?parts=7")
    assert seven["parts"]["value"] == 7 and len(seven["prompt_names"]) == 7 and seven["workflow"] == f"{base}?parts=7"
    assert generate.template_info(c, row, client, workflow=f"{base}?parts=99")["parts"]["value"] == 24  # kept within its limits
    g = generate.plan(c, row, {"workflow": f"{base}?parts=7", "seed_mode": "list", "seed_spec": "1", "prompt": {"positive": "She waves."}}, client)["send"][0]["graph"]
    assert sum(n["class_type"] == "ShelfWanContinue" for n in g.values()) == 7 and [sum(k.startswith("part_") for k in n["inputs"]) for n in g.values() if n["class_type"] == "ShelfJoinParts"] == [7]
    assert sum(n["class_type"] == "LoraLoaderModelOnly" and n["inputs"]["lora_name"].startswith("SVI_v2_PRO") for n in g.values()) == 2


def test_a_long_ltx_video_is_made_in_the_parts_chosen_with_its_sound_joined(env, monkeypatch):  # noqa: F811
    root, fc, client = env
    monkeypatch.setattr(generate.shelf_mod, "missing", lambda client, graph: [])
    monkeypatch.setattr(generate.graph_mod, "check", lambda graph, node: [])
    have = generate.shelf_mod.model_files
    monkeypatch.setattr(generate.shelf_mod, "model_files", lambda client: {**have(client), "ltx-2.5-22b-distilled-transformer-comfy-int8-convrot.safetensors":
                                                                          ("UNETLoader", "unet_name", "diffusion")})
    c, row = db.connect(), _template()
    base = converting.TEMPLATE + "local:shelf/Video/ltx25_long_video.json"
    info = generate.template_info(c, row, client, workflow=f"{base}?parts=3")
    assert info["parts"]["value"] == 3 and len(info["prompt_names"]) == 3, info["prompt_names"]
    g = generate.plan(c, row, {"workflow": f"{base}?parts=3", "seed_mode": "list", "seed_spec": "1", "prompt": {"positive": "She waves."}}, client)["send"][0]["graph"]
    assert [sum(k.startswith("part_") for k in n["inputs"]) for n in g.values() if n["class_type"] == "ShelfJoinParts"] == [3] and sum(n["class_type"] == "AudioConcat" for n in g.values()) == 2
    assert not any(x["key"] == "seconds" for x in info["settings"])  # each part's length is fixed: Parts makes the length
    one = converting.TEMPLATE + "local:shelf/Video/ltx25_image_to_video.json"
    assert {"key": "seconds", "label": "Seconds", "type": "int", "value": 5} in generate.template_info(c, row, client, workflow=one)["settings"]
    g = generate.plan(c, row, {"workflow": one, "seed_mode": "list", "seed_spec": "1", "settings": {"seconds": 12}}, client)["send"][0]["graph"]
    assert [n["inputs"]["value"] for n in g.values() if n.get("_meta", {}).get("title") == "Seconds"] == [12]


def test_a_long_h3_video_is_one_video_made_a_window_at_a_time(env, monkeypatch):  # noqa: F811
    root, fc, client = env
    monkeypatch.setattr(generate.shelf_mod, "missing", lambda client, graph: [])
    monkeypatch.setattr(generate.graph_mod, "check", lambda graph, node: [])
    have = generate.shelf_mod.model_files
    monkeypatch.setattr(generate.shelf_mod, "model_files", lambda client: {**have(client), "minimax_h3_fl2va_pruned_int8_convrot.safetensors":
                                                                          ("UNETLoader", "unet_name", "diffusion")})
    c, row = db.connect(), _template()
    base = converting.TEMPLATE + "local:shelf/Video/h3_long_video.json"
    info = generate.template_info(c, row, client, workflow=f"{base}?parts=17")
    assert info["parts"]["value"] == 17 and info["model"] == "minimax_h3_fl2va_pruned_int8_convrot.safetensors" and not info["problem"]
    from app import prompt_parts
    story = prompt_parts.write([f"She waves, {k} times." for k in range(1, 18)])
    ask = {"workflow": f"{base}?parts=17", "seed_mode": "list", "seed_spec": "1"}
    g = generate.plan(c, row, ask | {"prompt": {"positive": story}}, client)["send"][0]["graph"]
    assert [n["inputs"]["value"] for n in g.values() if n.get("_meta", {}).get("title") == "Frames"] == [124 + 16 * 85]  # about a minute
    # the prompt is written in parts, and each window is made from its own: given the whole story, every window acted
    # out its opening (one clip and sixteen variations of it). No language model runs in the job: the parts are read
    assert [n["inputs"]["value"] for n in g.values() if n.get("_meta", {}).get("title") == "Prompt"] == [story]
    assert [n["inputs"]["split_conds_to_windows"] for n in g.values() if n["class_type"] == "MiniMaxH3ContextWindows"] == [True]
    told = [n for n in g.values() if n["class_type"] == "MiniMaxH3ImageToVideo"]
    read = [g[n["inputs"]["prompt"][0]] for n in told]
    assert len(told) == 17 and all(r["class_type"] == "RegexExtract" for r in read) and not any(n["class_type"] == "TextGenerateV2" for n in g.values())
    import re
    assert [re.search(r["inputs"]["regex_pattern"], story, re.S).group(1).strip() for r in read] == [f"She waves, {k} times." for k in range(1, 18)]
    # the job opens on the canvas as the template (a box for each part), with what was typed, not as every node
    from app import canvas_template
    as_made = canvas_template.of_job(g, client.object_info().get)
    assert as_made is not None and len(as_made["nodes"]) < len(g)
    assert json.dumps(story)[1:-1] in json.dumps(as_made)
    # the template's own prompt is an example in as many parts as chosen
    assert generate.plan(c, row, {"workflow": f"{base}?parts=3", "seed_mode": "list", "seed_spec": "1"}, client)["send"]
    assert info["parts"]["written"]
    # a prompt that is not in the parts chosen makes no job, and says what to change
    for words, why in (("She waves.", "not written in parts"), (prompt_parts.write(["a", "b"]), "has 2 parts and the video has 17")):
        with pytest.raises(generate.GenError, match=why):
            generate.plan(c, row, ask | {"prompt": {"positive": words}}, client)

def test_the_shipped_entries_name_templates_that_exist():
    for e in prefs.default("convert.menu.entries"):
        rid, _, rel = e["path"].removeprefix("local:").partition("/")
        assert (ROOT / rel).is_file(), e["path"]
        assert converting.makes_video_from_a_picture(json.loads((ROOT / rel).read_text()))


def test_a_batch_makes_each_picture_s_own_video(env, monkeypatch):  # noqa: F811
    root, fc, client = env
    _has_wan(monkeypatch)
    c = db.connect()
    ids = [r["id"] for r in c.execute("SELECT id FROM images WHERE path LIKE '%.png' AND graph_json IS NOT NULL ORDER BY id LIMIT 3")]
    name = converting.TEMPLATE + "local:shelf/Video/wan22_image_to_video.json"
    req = {"image_ids": ids, "workflow": name, "seed_mode": "list", "seed_spec": "7", "prompt": {"positive": "The wind moves the leaves."}}
    w = generate.plan_many(c, req, client, None)
    assert (w["send"], w["failed"], w["reasons"]) == (3, 0, [])
    pictures = {p["upload"][1] for _, p in w["plans"]}
    assert len(pictures) == 3  # each job reads its own picture
    for _, p in w["plans"]:
        g = p["send"][0]["graph"]
        assert [n["inputs"]["image"] for n in g.values() if n["class_type"] == "LoadImage"] == [p["upload"][1]]
    got = generate.queue(c, w, req, client)
    assert got["sent"] == 3 and not pictures & set(fc.uploads)
    for pid in got["prompt_ids"]:
        jobqueue.hand_in(c, c.execute("SELECT * FROM queue WHERE id = ?", (pid,)).fetchone(), client)
    assert pictures <= set(fc.uploads)  # each with its job


def test_a_wan_high_noise_model_brings_its_own_low_noise_file(env, monkeypatch):  # noqa: F811
    from app import families, traits
    have = ["wan2.2_i2v_low_noise_14B_fp8_scaled.safetensors", "smoothMixWan2214B_i2vV20Low.safetensors", "wan22Enhanced_nsfwFASTMOVEV2Q8L.gguf"]
    assert families.low_partner("smoothMixWan2214B_i2vV20High.safetensors", have) == "smoothMixWan2214B_i2vV20Low.safetensors"
    assert families.low_partner("wan22Enhanced_nsfwFASTMOVEV2Q8H.gguf", have) == "wan22Enhanced_nsfwFASTMOVEV2Q8L.gguf"
    assert families.low_partner("NSFW V2 Q8 High.gguf", ["NSFW V2 Q8 Low.gguf"]) == "NSFW V2 Q8 Low.gguf"
    assert families.low_partner("model_hot.safetensors", ["model_lot.safetensors"]) is None  # a word, not a pair
    # a model for text in a workflow that starts from a picture (or the other way): told by the file names
    book = traits.Book(None)
    assert book.of("smoothMixWan2214B_t2vV40High.safetensors").starts_from == "t2v" and book.of("wan22RemixT2VI2V_x.safetensors").starts_from is None
    assert book.mismatch("smoothMixWan2214B_t2vV40High.safetensors", "wan2.2_i2v_high_noise_14B_fp8_scaled.safetensors")
    assert not book.mismatch("smoothMixWan2214B_i2vV20High.safetensors", "wan2.2_i2v_high_noise_14B_fp8_scaled.safetensors")
    assert not book.mismatch("wan2.2_ti2v_5B_fp16.safetensors", "wan2.2_i2v_high_noise_14B_fp8_scaled.safetensors")
    root, fc, client = env
    _has_wan(monkeypatch)
    real = client.combo
    files = {"UNETLoader": ["wan2.2_i2v_high_noise_14B_fp8_scaled.safetensors", *have[:2], "smoothMixWan2214B_i2vV20High.safetensors"],
             "UnetLoaderGGUF": ["wan22Enhanced_nsfwFASTMOVEV2Q8H.gguf", have[2]]}
    monkeypatch.setattr(client, "combo", lambda node, field, cache_s=60: files[node] if field == "unet_name" and node in files else real(node, field, cache_s))
    have_files = generate.shelf_mod.model_files
    monkeypatch.setattr(generate.shelf_mod, "model_files", lambda client: {**have_files(client), "smoothMixWan2214B_i2vV20High.safetensors": ("UNETLoader", "unet_name", "diffusion"),
                                                                          "wan22Enhanced_nsfwFASTMOVEV2Q8H.gguf": ("UnetLoaderGGUF", "unet_name", "diffusion")})
    c, row = db.connect(), _template()
    name = converting.TEMPLATE + "local:shelf/Video/wan22_image_to_video.json"

    def loaders(model):
        g = generate.plan(c, row, {"workflow": name, "model": model, "seed_mode": "list", "seed_spec": "1"}, client)["send"][0]["graph"]
        return sorted((n["class_type"], n["inputs"]["unet_name"]) for n in g.values() if "unet_name" in n.get("inputs", {}))
    info = generate.template_info(c, row, client, model="smoothMixWan2214B_i2vV20High.safetensors", workflow=name)
    assert not info["warning"] and not info["problem"]
    assert loaders("smoothMixWan2214B_i2vV20High.safetensors") == [("UNETLoader", "smoothMixWan2214B_i2vV20High.safetensors"), ("UNETLoader", "smoothMixWan2214B_i2vV20Low.safetensors")]
    assert loaders("wan22Enhanced_nsfwFASTMOVEV2Q8H.gguf") == [("UnetLoaderGGUF", "wan22Enhanced_nsfwFASTMOVEV2Q8H.gguf"), ("UnetLoaderGGUF", "wan22Enhanced_nsfwFASTMOVEV2Q8L.gguf")]


def test_an_engine_that_does_not_answer_leaves_the_template_asked_for_and_says_so(env, monkeypatch):  # noqa: F811
    """No other workflow in the template's place: the window keeps the template, says it could not be read, and
    cannot queue (the picture's own workflow came instead, as if asked for)."""
    root, fc, client = env
    name = converting.TEMPLATE + "local:shelf/Video/wan22_image_to_video.json"

    def busy(*a, **k):
        raise generate.comfy.ComfyError("ComfyUI is not reachable at http://127.0.0.1:8288.")
    monkeypatch.setattr(type(client), "options", busy)
    info = generate.template_info(db.connect(), _template(), client, workflow=name)
    assert info["workflow"] == name and [w["name"] for w in info["workflows"]] == [name]
    assert info["problem"] and "could not be read" in info["problem"] and not info["comfy"]["ok"]
    own = generate.template_info(db.connect(), _template(), client)  # nothing asked for: the picture's own, as ever
    assert own["workflow"] == generate.OWN and not own["problem"]


def test_a_menu_a_user_changed_gets_the_new_entries():
    import importlib
    import sqlite3
    m = importlib.import_module("app.migrations.0064_long_video_entries")
    c = sqlite3.connect(":memory:")
    c.execute("CREATE TABLE settings (key TEXT PRIMARY KEY, value TEXT)")
    mine = [{"path": "local:shelf/Video/wan22_image_to_video.json", "name": "Quick", "description": ""}]
    c.execute("INSERT INTO settings VALUES ('pref@2:convert.menu.entries', ?)", (json.dumps(mine),))
    m.up(c)
    m.up(c)  # (once only)
    importlib.import_module("app.migrations.0065_ltx_video_entries").up(c)
    importlib.import_module("app.migrations.0066_h3_video_entries").up(c)
    got = json.loads(c.execute("SELECT value FROM settings").fetchone()[0])
    assert [e["name"] for e in got] == ["Quick", "Long video, a prompt per part", "Long story from your words", "LTX-2.5, with sound",
                                        "Long video with sound (LTX-2.5)", "MiniMax H3, with sound", "Long video with sound (MiniMax H3)"]


def test_a_video_made_from_a_picture_takes_the_pictures_collection_and_tags(env, monkeypatch):  # noqa: F811
    """Convert to video, with any template (Wan, each LTX): the job has its picture's collection and tags, with the
    picture's prompt kept and with new words."""
    from app import users
    from app.attributes import creation, storage
    root, fc, client = env
    monkeypatch.setattr(generate.shelf_mod, "missing", lambda client, graph: [])
    monkeypatch.setattr(generate.graph_mod, "check", lambda graph, node: [])

    class Has(dict):  # an engine that has every model file
        def __contains__(self, k): return True
        def __getitem__(self, k): return ("UNETLoader", "unet_name", "diffusion")
        def get(self, k, d=None): return ("UNETLoader", "unet_name", "diffusion")
    monkeypatch.setattr(generate.shelf_mod, "model_files", lambda client: Has())
    c, row = db.connect(), _template()
    P = users.profile_id()
    storage.put(c, "collection", P, "prompt", [row["prompt_hash"]], ["char/blonde"])
    storage.put(c, "tags", P, "prompt", [row["prompt_hash"]], ["a", "b"])
    c.commit()
    for f in ("wan22_image_to_video", "ltx2_image_to_video", "ltx23_image_to_video", "ltx25_image_to_video"):
        for words in (None, f"new words for {f}"):
            req = {"workflow": converting.TEMPLATE + f"local:shelf/Video/{f}.json", "seed_mode": "list", "seed_spec": "1", **({"prompt": {"positive": words}} if words else {})}
            pid = generate.submit(c, row, req, client)["prompt_ids"][0]
            assert creation.of_job(c, pid, P) == {"collection": "char/blonde", "tags": ["a", "b"]}, (f, words)


def test_a_workflow_is_told_by_what_it_makes_from_what():
    """Text to image, image to image, text to video, image to video, video to video: from the nodes that load and save."""
    save, video = {"class_type": "SaveImage", "inputs": {}}, {"class_type": "SaveVideo", "inputs": {}}
    load, loadv = {"class_type": "LoadImage", "inputs": {}}, {"class_type": "LoadVideo", "inputs": {}}
    assert [converting.kind_of(g) for g in ({"1": save}, {"1": load, "2": save}, {"1": video}, {"1": load, "2": video}, {"1": loadv, "2": video})] \
        == ["t2i", "i2i", "t2v", "i2v", "v2v"]


def test_a_model_picked_in_a_templates_window_brings_the_template_made_for_it():
    """In MiniMax H3's window, FastH3 brings FastH3's own template (its 8 steps), and the base model back brings back
    the window's first template, not another of the same model. A model no template was made for stays in this one."""
    from app.choosing import template
    h3, fast = "template:local:shelf/Video/h3_image_to_video.json", "template:local:shelf/Video/fasth3_image_to_video.json"
    f = "fastvideo_fasth3_8step_v2_pruned_int8_convrot.safetensors"
    assert template.for_model(h3, f, h3) == fast
    assert template.for_model(fast, "minimax_h3_fl2va_pruned_int8_convrot.safetensors", h3) == h3
    assert template.for_model(h3, "minimax_h3_fl2va_bf16.safetensors", h3) == h3  # its own model, in another precision
    assert template.for_model(h3, "some_h3_finetune.safetensors", h3) == h3


def test_a_template_is_of_the_family_of_the_encoder_of_its_prompt_not_of_a_story_writer():
    """Wan 2.2, a story in 3 parts: a language model (loaded as LTX's text encoder) writes the parts' prompts; the
    video is Wan's, so New task offers Wan's models."""
    import random

    from app import canvas
    from app.anatomy import Anatomy
    from tests.test_templates import DEFS
    for name in ("wan22_story_3_parts", "wan22_image_to_video"):
        g = canvas.to_api(json.loads((ROOT / "Video" / f"{name}.json").read_text()), DEFS, random.Random(0))
        assert Anatomy(g).family == "wan", name


def test_a_two_pass_workflow_offers_each_pair_by_its_high_noise_file(env):  # noqa: F811
    root, fc, client = env
    from tests import fake_comfy
    files = ["Wan/wan2.2_i2v_high_noise_14B_fp8_scaled.safetensors", "Wan/wan2.2_i2v_low_noise_14B_fp8_scaled.safetensors",
             "Wan/Wan2.2_Remix_NSFW_i2v_14b_high_lighting_fp8_e4m3fn_v3.0.safetensors", "Wan/Wan2.2_Remix_NSFW_i2v_14b_low_lighting_fp8_e4m3fn_v3.0.safetensors",
             "ltx-2.3-22b-dev-fp8.safetensors"]
    old = fake_comfy.OPTIONS["UNETLoader"]["unet_name"]
    fake_comfy.OPTIONS["UNETLoader"]["unet_name"] = [*old, *files]
    try:
        wf = converting.TEMPLATE + "local:shelf/Video/wan22_story_3_parts.json"
        info = generate.template_info(db.connect(), _template(), client, workflow=wf, origin=wf)
    finally:
        fake_comfy.OPTIONS["UNETLoader"]["unet_name"] = old
    assert info["family"] == "wan"
    assert [(g["family"], [f["file"] for f in g["files"]]) for g in info["models"]] == [("wan", [files[0], files[2]])]


def test_a_template_in_new_task_starts_on_your_default_model(env, monkeypatch):  # noqa: F811
    """Use by default: Convert to video's window starts on your model of the template's family and kind; a model
    picked in the window still wins."""
    from app import defaults
    root, fc, client = env
    have = generate.shelf_mod.model_files
    mine = ("Wan/Remix_i2v_high.safetensors", "Wan/Remix_i2v_low.safetensors")
    monkeypatch.setattr(generate.shelf_mod, "missing", lambda client, graph: [])
    monkeypatch.setattr(generate.graph_mod, "check", lambda graph, node: [])
    monkeypatch.setattr(generate.shelf_mod, "model_files", lambda client: {**have(client), **{
        f: ("UNETLoader", "unet_name", "diffusion") for f in (*mine, *(f"wan2.2_i2v_{k}_noise_14B_fp8_scaled.safetensors" for k in ("high", "low")))}})
    c, row = db.connect(), _template()
    name = converting.TEMPLATE + "local:shelf/Video/wan22_image_to_video.json"
    defaults.choose(c, mine[0], "wan", ["i2v"], True)
    try:
        assert generate.template_info(c, row, client, workflow=name)["model"] == mine[0]
        base = "wan2.2_i2v_high_noise_14B_fp8_scaled.safetensors"
        assert generate.template_info(c, row, client, workflow=name, model=base)["model"] == base  # picked in the window
    finally:
        defaults.choose(c, mine[0], "", [], False)


def test_new_task_from_a_video_made_from_a_picture_keeps_to_video_workflows(env, monkeypatch):  # noqa: F811
    """A video made with MiniMax H3's image to video template, opened in New task with a remix of H3 that loads as a
    checkpoint: it opened on H3's txt2img with Then enhance, a picture workflow, because the video's own workflow
    (which loads a diffusion model) was ruled out for that file."""
    root, fc, client = env
    monkeypatch.setattr(generate.shelf_mod, "missing", lambda client, graph: [])
    monkeypatch.setattr(generate.graph_mod, "check", lambda graph, node: [])
    have = generate.shelf_mod.model_files
    remix = "FeiHou_MiniMax-H3_Remix_HSA_turbo_v0.8_int8.safetensors"
    monkeypatch.setattr(generate.shelf_mod, "model_files", lambda client: {**have(client), "minimax_h3_fl2va_pruned_int8_convrot.safetensors":
                                                                          ("UNETLoader", "unet_name", "diffusion"),
                                                                          remix: ("CheckpointLoaderSimple", "ckpt_name", "checkpoint")})
    c, row = db.connect(), _template()
    made = generate.plan(c, row, {"workflow": converting.TEMPLATE + "local:shelf/Video/h3_image_to_video.json", "seed_mode": "list", "seed_spec": "28"}, client)
    was = (row["path"], row["graph_json"])
    c.execute("UPDATE images SET path = ?, graph_json = ? WHERE id = ?", (str(root / "clip.mp4"), json.dumps(made["send"][0]["graph"]), row["id"]))
    c.commit()
    try:
        video = c.execute("SELECT * FROM images WHERE id = ?", (row["id"],)).fetchone()
        for model in (None, remix):
            info = generate.template_info(c, video, client, model=model)
            assert info["workflow"] == generate.OWN and not info["problem"], (model, info["workflow"], info["problem"])
            assert [w["name"] for w in info["workflows"]] == [generate.OWN] and not info["can_enhance"], info["workflows"]
    finally:
        c.execute("UPDATE images SET path = ?, graph_json = ? WHERE id = ?", (*was, row["id"]))
        c.commit()
