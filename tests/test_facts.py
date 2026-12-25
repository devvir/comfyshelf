"""What the side panel says was chosen for a file (app/facts.py), read from its job alone."""
import json
import random
from pathlib import Path

import pytest

from app import canvas, facts
from tests.test_templates import DEFS

ROOT = Path(__file__).resolve().parent.parent / "templates"


def _job(name: str) -> dict:
    return canvas.to_api(json.loads((ROOT / f"{name}.json").read_text()), DEFS, random.Random(0))


def _rows(job: dict) -> dict:
    return {(f["group"], f["label"]): f["value"] for f in facts.of(job)}


@pytest.mark.parametrize("name, made, sound", [
    ("Video/wan22_image_to_video", "in one go", "none"), ("Video/fasth3_text_to_video", "in one go", "made with the video"),
    ("Video/wan22_long_video_svi", "in 4 parts", "none"), ("Video/ltx25_long_video", "in 4 parts", "made with the video"),
    ("Video/wan22_fix_identity", "in 2 parts", "the source video's")])
def test_a_video_says_how_it_was_made_and_where_its_sound_is_from(name, made, sound):
    rows = _rows(_job(name))
    assert (rows[("video", "made")], rows[("video", "sound")]) == (made, sound)


def test_a_video_s_length_files_and_steps_are_said_whatever_node_sets_them():
    wan, h3, ltx = (_rows(_job(f"Video/{x}_image_to_video")) for x in ("wan22", "h3", "ltx25"))
    assert wan[("video", "length chosen")] == h3[("video", "length chosen")] == ltx[("video", "length chosen")] == "5 s"
    assert wan[("model", "text encoder")] == "umt5_xxl_fp8_e4m3fn_scaled" and h3[("model", "audio VAE")] == "minimax_h3_audio_vae_fp32"
    assert ltx[("sampling", "steps")] == "8, then 3"  # a schedule written out noise level by noise level


def test_the_settings_a_box_offers_are_rows_by_their_names_there_with_this_job_s_values():
    """Whatever the workflow: the names come with the job, so one made on the canvas says its own."""
    wf = json.loads((ROOT / "Video/slower_video.json").read_text())
    wf["definitions"]["subgraphs"][0]["inputs"][1]["label"] = "Slowness"
    i = wf["definitions"]["subgraphs"][0]["inputs"][1]["name"]
    job = canvas.to_api(wf, DEFS, random.Random(0))
    offered = {name for n in job.values() for name in (n["_meta"].get("set") or {}).values()}
    assert "Slowness" in offered, (i, offered)
    assert _rows(job)[("settings", "slowness")] == "2"
    assert [(f["group"], f["label"]) for f in facts.applied(job)] == [("applied", "workflow"), ("applied", "frame interpolation"), ("applied", "slowness")]


def test_prompts_seeds_and_model_files_are_not_said_twice():
    for f in sorted((ROOT / "Video").glob("*.json")):
        for r in facts.of(_job(f"Video/{f.stem}")):
            assert r["value"] and r["label"].lower() not in ("prompt", "seed", "negative prompt"), (f.stem, r)
            assert "You write prompts for" not in r["value"], (f.stem, r)  # what the template tells its writer
            assert r["group"] != "settings" or ".safetensors" not in r["value"], (f.stem, r)


def test_a_job_nothing_is_known_about_has_no_rows_and_no_error():
    assert facts.of(None) == facts.of({}) == []
    assert facts.of({"1": {"class_type": "Mystery", "inputs": {"a": ["9", 0]}}})
