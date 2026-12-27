"""New task opened for a kind (text to video, image to image...): the best template of that kind for the models there
are, any family's model to pick, each bringing its own family's template (converting.by_kind, choosing/template.py)."""
import pytest

from app import converting, db, generate
from tests.test_generate import _template, env  # noqa: F401 - the fixture

FILES = {"Wan/wan2.2_t2v_high_noise_14B_fp8_scaled.safetensors": "diffusion", "Wan/wan2.2_t2v_low_noise_14B_fp8_scaled.safetensors": "diffusion",
         "LTX/ltx-2-19b-distilled.safetensors": "checkpoint", "Wan/wan2.2_i2v_high_noise_14B_fp8_scaled.safetensors": "diffusion",
         "Wan/wan2.2_i2v_low_noise_14B_fp8_scaled.safetensors": "diffusion", "Wan/wan2.2_s2v_14B_fp8_scaled.safetensors": "diffusion"}


@pytest.fixture
def videos(env, monkeypatch):  # noqa: F811
    root, fc, client = env
    have = generate.shelf_mod.model_files
    cls = {"diffusion": ("UNETLoader", "unet_name", "diffusion"), "checkpoint": ("CheckpointLoaderSimple", "ckpt_name", "checkpoint")}
    monkeypatch.setattr(generate.shelf_mod, "model_files", lambda c: {**have(c), **{f: cls[k] for f, k in FILES.items()}})
    monkeypatch.setattr(generate.shelf_mod, "models", lambda c, cl: {"wan": [f for f in FILES if f.startswith("Wan")], "ltx": [f for f in FILES if f.startswith("LTX")]})
    monkeypatch.setattr(generate.shelf_mod, "missing", lambda client, graph: [])
    monkeypatch.setattr(generate.graph_mod, "check", lambda graph, node: [])
    return client


def test_every_kind_from_text_or_a_picture_has_templates_and_none_needs_what_new_task_cannot_give():
    for kind in ("t2v", "i2i", "i2v"):
        found = converting.of_kind(kind)
        assert found and all(converting.usable(converting.read(t["path"])) for t in found), kind
    edits = [t["path"] for t in converting.of_kind("i2i")]
    assert any("image_to_image" in p for p in edits) and any("edit_with_words" in p for p in edits)
    assert not any("inpaint" in p or "restore_photo" in p for p in edits)  # a mask to paint; a window of its own
    assert not any("first_last" in t["path"] for t in converting.of_kind("i2v"))  # two pictures


def test_a_video_from_text_starts_on_a_model_you_have_and_offers_every_family_that_makes_one(videos):
    row = generate.blank_row(videos)
    info = generate.template_info(db.connect(), row, videos, workflow="kind:t2v")
    assert info["origin"] == "kind:t2v" and info["kind"] == "t2v" and not info["problem"]
    assert info["family"] in ("wan", "ltx") and info["workflow"].startswith("template:")
    assert {g["family"] for g in info["models"]} == {"wan", "ltx"}
    other = next(f["file"] for g in info["models"] if g["family"] != info["family"] for f in g["files"])
    then = generate.template_info(db.connect(), row, videos, None, other, info["workflow"], origin=info["origin"])
    assert then["model"] == other and then["family"] != info["family"] and then["kind"] == "t2v" and not then["problem"]
    assert {g["family"] for g in then["models"]} == {"wan", "ltx"}  # still every family
    # another of the family's templates, picked by hand, stays
    more = [w["name"] for w in then["workflows"] if w["name"] != then["workflow"]]
    if more:
        assert generate.template_info(db.connect(), row, videos, None, other, more[0], origin="kind:t2v")["workflow"] == more[0]


def test_a_task_opened_for_a_kind_is_queued_as_the_window_shows_it(videos):
    row = generate.blank_row(videos)
    info = generate.template_info(db.connect(), row, videos, workflow="kind:t2v")
    p = generate.plan(db.connect(), row, {"blank": True, "model": info["model"], "workflow": info["workflow"], "seed_mode": "list", "seed_spec": "7",
                                          "prompt": {"positive": "a red kite", "negative": ""}}, videos)
    graph = p["send"][0]["graph"]
    assert converting.kind_of(graph) == "t2v" and not p.get("upload")
    assert any("a red kite" in str(v) for n in graph.values() for v in n["inputs"].values())


def test_a_photograph_without_a_workflow_can_become_a_video_or_be_redrawn(videos, tmp_path):
    c = db.connect()
    from tests.samples import write_png
    from app import scanner
    p = write_png(tmp_path / "scan" / "photo.png", None)
    scanner.scan([tmp_path / "scan"], [], log=lambda *_: None)
    iid = c.execute("SELECT id FROM images WHERE path = ?", (str(p),)).fetchone()[0]
    row = generate.template_row(c, iid, any_file=True)
    for kind in ("i2v", "i2i"):
        info = generate.template_info(c, row, videos, workflow=f"kind:{kind}")
        assert info["kind"] == kind and not info["problem"] and info["prompt"]["positive"] == "", info["problem"]
    with pytest.raises(generate.GenError, match="No image or video"):  # Enhance's own steps need how it was made
        generate.template_row(c, iid)
    with pytest.raises(generate.GenError, match="no ComfyUI workflow"):  # nothing of its own to make again
        generate.choose(c, row, videos, None)


def test_a_kind_no_workflow_makes_says_so(videos, monkeypatch):
    monkeypatch.setattr(converting, "of_kind", lambda kind, c=None: [])
    info = generate.template_info(db.connect(), generate.blank_row(videos), videos, workflow="kind:t2v")
    assert "no text to video workflow" in info["problem"]


def test_a_longer_video_is_the_same_window_made_in_parts(videos):
    """New task from a picture: more seconds than one go is good for brings the template that makes it in parts, and a
    length in seconds is the workflow's in frames."""
    c, row, way = db.connect(), _template(), "template:local:shelf/Video/wan22_image_to_video.json"
    info = generate.template_info(c, row, videos, workflow=way)
    assert (info["length"]["way"], info["length"]["most"], info["origin"]) == ("one_go", 5, way)
    assert next(s for s in info["settings"] if s["key"] == "seconds")["value"] == 5.0
    longer = generate.template_info(c, row, videos, None, info["model"], info["length"]["parts"] + "?parts=3", origin=way)
    assert longer["workflow"].endswith("wan22_long_video_svi.json?parts=3") and longer["parts"]["value"] == 3 and longer["length"]["way"] == "parts"
    assert longer["model"] == info["model"] and not longer["problem"]
    from app.choosing import template  # a model of the user's own, no template made for it: the way stays too
    assert template.for_model(longer["workflow"], "Wan/my_i2v_high.safetensors", way) == longer["workflow"]
    p = generate.plan(c, row, {"model": info["model"], "workflow": way, "settings": {"seconds": 7}, "seed_mode": "list", "seed_spec": "7", "prompt": {"positive": "x", "negative": ""}}, videos)
    lengths = {v for n in p["send"][0]["graph"].values() for v in n["inputs"].values() if v in (81, 113) and isinstance(v, int)}
    assert lengths == {113}  # 7 s at 16 a second, on Wan's 4 x n + 1


def test_a_template_that_takes_a_sound_asks_for_the_file_and_its_job_is_given_it(videos, tmp_path, monkeypatch):
    """Sound to video: the window says a sound is taken; queued without one, it says to choose one; with one, the job's
    Load Audio node names the file, which goes to the engine with the job (not the template's example name)."""
    from app import context, sounds, users
    monkeypatch.setattr(context.settings, "data_dir", tmp_path, raising=False)
    c, row, way = db.connect(), _template(), "template:local:shelf/Video/wan22_sound_to_video.json"
    info = generate.template_info(c, row, videos, workflow=way)
    assert info["sound"] and not info["problem"], info["problem"]
    assert not generate.template_info(c, row, videos, workflow="template:local:shelf/Video/wan22_image_to_video.json")["sound"]
    req = {"model": info["model"], "workflow": way, "seed_mode": "list", "seed_spec": "7", "prompt": {"positive": "x", "negative": ""}}
    with pytest.raises(generate.GenError, match="Choose a sound file"):
        generate.plan(c, row, req, videos)
    with pytest.raises(sounds.NotKept):
        sounds.keep(context.settings, users.profile_id(), "notes.txt", b"x")
    kept = sounds.keep(context.settings, users.profile_id(), "My song.MP3", b"ID3 not really a song")
    assert kept == sounds.keep(context.settings, users.profile_id(), "again.mp3", b"ID3 not really a song")  # the same file: the same one
    p = generate.plan(c, row, {**req, "sound": kept}, videos)
    loads = [n for n in p["send"][0]["graph"].values() if n["class_type"] == "LoadAudio"]
    assert [n["inputs"]["audio"] for n in loads] == [f"shelf-sound-{kept}"]
    assert tuple(p["sound"]) == (str(sounds.folder(context.settings, users.profile_id()) / kept), f"shelf-sound-{kept}")
    with pytest.raises(generate.GenError, match="no longer kept"):
        generate.plan(c, row, {**req, "sound": "0123456789abcdef.mp3"}, videos)
