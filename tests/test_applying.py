"""A template applied to a file from the Enhance menu: the settings on its box, shown in a window and changed there."""
import json
import random
from pathlib import Path

from app import canvas
from app.routes import applying
from tests.test_templates import DEFS

ROOT = Path(__file__).resolve().parent.parent / "templates"


def test_the_window_shows_the_settings_on_the_box_and_a_change_reaches_the_job():
    wf = json.loads((ROOT / "Video" / "wan22_extend_video.json").read_text())
    shown = {s["name"]: s for s in applying._settings(wf, DEFS)}
    assert list(shown) == ["Prompt", "Wan high-noise model", "Wan low-noise model", "length", "colour method", "colour strength", "seed"]  # the colours: kept from the first picture (ColorTransfer)
    assert shown["Prompt"]["kind"] == "STRING" and shown["Prompt"]["multiline"]
    assert shown["length"]["kind"] == "INT" and shown["length"]["value"] == 81 and shown["length"]["step"]
    assert shown["Wan high-noise model"]["kind"] == "COMBO" and shown["Wan high-noise model"]["options"] is not None
    applying._set(wf, {"Prompt": "a red fox runs off", "length": 49}, DEFS)
    job = canvas.to_api(wf, DEFS, random.Random(0))
    assert "a red fox runs off" in [n["inputs"].get("text") for n in job.values()]
    assert [n["inputs"]["length"] for n in job.values() if n["class_type"] == "WanImageToVideo"] == [49]
    # the video as it was, then the new part: joined without encoding the video again (its frames copied)
    joined = next(n for n in job.values() if n["class_type"] == "ConcatenateVideo")
    assert job[joined["inputs"]["videos.video0"][0]]["class_type"] == "LoadVideo"
    assert job[joined["inputs"]["videos.video1"][0]]["class_type"] == "CreateVideo"
    seeds = {n["inputs"]["noise_seed"] for n in job.values() if n["class_type"] == "KSamplerAdvanced" and n["inputs"]["add_noise"] == "enable"}
    assert len(seeds) == 1 and seeds != {0}  # a seed not given: a new try's, not the template's idle 0
    applying._set(wf, {"seed": 7}, DEFS)
    assert {n["inputs"]["noise_seed"] for n in canvas.to_api(wf, DEFS, random.Random(0)).values()
            if n["class_type"] == "KSamplerAdvanced" and n["inputs"]["add_noise"] == "enable"} == {7}


def test_a_template_without_a_box_has_no_settings_to_show():
    wf = json.loads((ROOT / "Basics" / "simple_image.json").read_text())
    assert applying._settings(wf, DEFS) == []


def test_the_window_lists_the_model_files_the_engine_lacks_with_where_to_get_them():
    wf = json.loads((ROOT / "Video" / "slower_video.json").read_text())
    got = applying._missing(wf, DEFS)  # this engine has no frame interpolation model
    assert [(m["name"], m["where"]) for m in got] == [("film_net_fp16.safetensors", "models/frame_interpolation")] and got[0]["url"].startswith("https://")
    film = {"input": {"required": {"model_name": ["COMBO", {"options": ["film_net_fp16.safetensors"]}]}}}
    assert applying._missing(wf, lambda t: film if t == "FrameInterpolationModelLoader" else DEFS(t)) == []


def test_a_seed_in_the_window_is_random_for_each_job_unless_one_is_typed(monkeypatch):
    from types import SimpleNamespace
    monkeypatch.setattr(applying, "_defs", lambda fresh=False: SimpleNamespace(get=DEFS))
    monkeypatch.setattr(applying, "_latest_prompt", lambda c, iid, artifact=None: None)
    monkeypatch.setattr(applying.db, "connect", lambda: None)
    got = {s["name"]: s for s in applying.settings(1, "local:shelf/Video/wan22_extend_video.json")["settings"]}
    assert got["seed"]["random"] and got["seed"]["value"] is None and not got["length"].get("random")


def test_fix_identity_picks_the_person_on_the_first_frame_and_makes_any_length_in_parts(monkeypatch):
    """Fix identity: the person is points on the video's first frame (none until clicked); the video is made in parts
    of 81 frames, as many as its length needs, each continuing the part before."""
    from types import SimpleNamespace
    monkeypatch.setattr(applying, "_defs", lambda fresh=False: SimpleNamespace(get=DEFS))
    monkeypatch.setattr(applying, "_latest_prompt", lambda c, iid, artifact=None: "She walks along the beach.")
    monkeypatch.setattr(applying.db, "connect", lambda: None)
    path = "local:shelf/Video/wan22_fix_identity.json"
    got = {s["name"]: s for s in applying.settings(1, path)["settings"]}
    assert got["Person"]["points"] and got["Person"]["value"] == "" and got["Prompt"]["value"] == "She walks along the beach."
    assert got["seed"]["random"]
    assert applying._points('[{"x": 10, "y": 20}]') == [{"x": 10, "y": 20}] and applying._points("") == [] and applying._points("nope") == []
    part = {"frames": 81, "step": 76}
    assert [applying.parts_for(n, part) for n in (None, 40, 81, 82, 157, 158, 241)] == [1, 1, 1, 2, 2, 3, 4]
    wf, _ = applying._template(path)
    for frames, parts in ((49, 1), (161, 3)):
        monkeypatch.setattr(applying, "_path_of", lambda c, iid, artifact=None: ROOT / "Video" / "wan22_fix_identity.json")
        monkeypatch.setattr(applying.media, "timing", lambda p, n=frames: (16.0, n))
        built = applying._for_file(None, wf, 1)
        applying._set(built, {"Person": '[{"x": 300, "y": 200}]'}, DEFS)
        job = canvas.to_api(built, DEFS, random.Random(0))
        made = [n for n in job.values() if n["class_type"] == "WanSCAILToVideo"]
        assert len(made) == parts, (frames, len(made))
        assert sum(1 for m in made if "previous_frames" in m["inputs"]) == parts - 1  # each part after the first continues the one before
        where = [n["inputs"]["positive_coords"] for n in job.values() if n["class_type"] == "SAM3_Detect"]
        assert len(where) == 1 and job[where[0][0]]["inputs"]["value"] == '[{"x": 300, "y": 200}]'  # the points clicked
        seeds = {n["inputs"]["noise_seed"] for n in job.values() if n["class_type"] == "SamplerCustom"}
        assert len(seeds) == 1  # one seed for every part


def test_fix_face_draws_only_the_face_and_keeps_every_other_pixel(monkeypatch):
    """Fix face: the face is a point on the first frame; SAM3 follows that person and every face, and where they meet
    is drawn again by VACE, part after part; the result is pasted on the video's own frames through that mask, so
    nothing else changes. Each part after the first keeps its first frames as the part before made them."""
    from types import SimpleNamespace
    monkeypatch.setattr(applying, "_defs", lambda fresh=False: SimpleNamespace(get=DEFS))
    monkeypatch.setattr(applying, "_latest_prompt", lambda c, iid, artifact=None: "She walks along the beach.")
    monkeypatch.setattr(applying.db, "connect", lambda: None)
    path = "local:shelf/Video/wan21_fix_face.json"
    got = {s["name"]: s for s in applying.settings(1, path)["settings"]}
    assert got["Face"]["points"] and got["Face"]["value"] == ""
    wf, _ = applying._template(path)
    for frames, parts in ((49, 1), (161, 3)):
        monkeypatch.setattr(applying, "_path_of", lambda c, iid, artifact=None: ROOT / "Video" / "wan21_fix_face.json")
        monkeypatch.setattr(applying.media, "timing", lambda p, n=frames: (16.0, n))
        built = applying._for_file(None, wf, 1)
        applying._set(built, {"Face": '[{"x": 300, "y": 200}]'}, DEFS)
        job = canvas.to_api(built, DEFS, random.Random(0))
        drawn = [n for n in job.values() if n["class_type"] == "WanVaceToVideo"]
        assert len(drawn) == parts and all("control_masks" in d["inputs"] and "reference_image" in d["inputs"] for d in drawn)
        kept = [n for n in job.values() if n["class_type"] == "BatchMasksNode"]
        assert len(kept) == parts - 1  # each part after the first: nothing drawn in the frames it continues
        tracked = [n for n in job.values() if n["class_type"] == "SAM3_VideoTrack"]
        assert {"initial_mask" in t["inputs"] for t in tracked} == {True, False}  # the person clicked, and every face
        assert any(n["class_type"] == "MaskComposite" and n["inputs"]["operation"] == "and" for n in job.values())  # their face only
        last = next(n for n in job.values() if n["class_type"] == "CreateVideo")
        pasted = job[last["inputs"]["images"][0]]
        assert pasted["class_type"] == "ImageCompositeMasked" and job[pasted["inputs"]["destination"][0]]["class_type"] == "GetVideoComponents"
