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
    assert list(shown) == ["Prompt", "Wan high-noise model", "Wan low-noise model", "length", "seed"]
    assert shown["Prompt"]["kind"] == "STRING" and shown["Prompt"]["multiline"]
    assert shown["length"]["kind"] == "INT" and shown["length"]["value"] == 81 and shown["length"]["step"]
    assert shown["Wan high-noise model"]["kind"] == "COMBO" and shown["Wan high-noise model"]["options"] is not None
    applying._set(wf, {"Prompt": "a red fox runs off", "length": 49}, DEFS)
    job = canvas.to_api(wf, DEFS, random.Random(0))
    assert "a red fox runs off" in [n["inputs"].get("text") for n in job.values()]
    assert [n["inputs"]["length"] for n in job.values() if n["class_type"] == "WanImageToVideo"] == [49]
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
    monkeypatch.setattr(applying, "_defs", lambda: SimpleNamespace(get=DEFS))
    monkeypatch.setattr(applying, "_latest_prompt", lambda c, iid, artifact=None: None)
    monkeypatch.setattr(applying.db, "connect", lambda: None)
    got = {s["name"]: s for s in applying.settings(1, "local:shelf/Video/wan22_extend_video.json")["settings"]}
    assert got["seed"]["random"] and got["seed"]["value"] is None and not got["length"].get("random")
