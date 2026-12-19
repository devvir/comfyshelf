"""Workflows with two samplers (Wan 2.2's high and low noise, a refiner): what the seed is in them. A sampler that
adds no noise never uses its seed, so jobs that differ only there are one job; one that adds noise of its own
follows the workflow's seed at its own distance."""
import copy

from app import workflow
from app.anatomy import Anatomy


def two_pass(seed=101, second=102, second_adds_noise=False):
    return {
        "1": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": "m.safetensors"}},
        "2": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["1", 1], "text": "waves on a beach"}},
        "3": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["1", 1], "text": "blurry"}},
        "4": {"class_type": "EmptyLatentImage", "inputs": {"width": 832, "height": 480, "batch_size": 1}},
        "5": {"class_type": "KSamplerAdvanced", "inputs": {"model": ["1", 0], "positive": ["2", 0], "negative": ["3", 0], "latent_image": ["4", 0],
              "add_noise": "enable", "noise_seed": seed, "steps": 4, "cfg": 1, "sampler_name": "euler", "scheduler": "simple",
              "start_at_step": 0, "end_at_step": 2, "return_with_leftover_noise": "enable"}},
        "6": {"class_type": "KSamplerAdvanced", "inputs": {"model": ["1", 0], "positive": ["2", 0], "negative": ["3", 0], "latent_image": ["5", 0],
              "add_noise": "enable" if second_adds_noise else "disable", "noise_seed": second, "steps": 4, "cfg": 1, "sampler_name": "euler",
              "scheduler": "simple", "start_at_step": 2, "end_at_step": 10000, "return_with_leftover_noise": "disable"}},
        "7": {"class_type": "VAEDecode", "inputs": {"samples": ["6", 0], "vae": ["1", 2]}},
        "8": {"class_type": "SaveImage", "inputs": {"images": ["7", 0], "filename_prefix": "x"}},
    }


def test_a_seed_never_used_does_not_make_two_jobs_of_one():
    """The canvas moves every seed along (101/102, 102/103...): the second pass adds no noise, so its seed is no part of the job."""
    assert workflow.signature(two_pass(101, 102)) == workflow.signature(two_pass(101, 555))
    assert workflow.signature(two_pass(101, 102)) != workflow.signature(two_pass(102, 102))


def test_jobs_made_with_the_canvas_seed_moving_along_give_the_same_new_jobs():
    """90 jobs (seeds 11..100, the second pass's 12..101), asked again with seeds 1-10: the same 10 jobs from each."""
    sigs = set()
    for s in range(11, 101):
        g = two_pass(s, s + 1)
        sigs.update(workflow.signatures(g, list(range(1, 11)), Anatomy(g).slots["seed"]))
    assert len(sigs) == 10


def test_a_second_sampler_adding_noise_follows_the_seed_at_its_distance():
    g = two_pass(101, 102, second_adds_noise=True)
    slot = Anatomy(g).slots["seed"]
    [r] = workflow.reseeded(g, [7], slot)
    assert (r["5"]["inputs"]["noise_seed"], r["6"]["inputs"]["noise_seed"]) == (7, 8)
    built = workflow.build(copy.deepcopy(g), seed=7)
    assert (built["5"]["inputs"]["noise_seed"], built["6"]["inputs"]["noise_seed"]) == (7, 8)
    assert workflow.signatures(g, [7], slot) == [workflow.signature(r)] == [workflow.signature(built)]


def test_signatures_kept_from_before_are_worked_out_again():
    """A job made before is still known as made: its kept signature had the unused seed in it."""
    import importlib
    import json
    import sqlite3
    from app import db
    c = sqlite3.connect(":memory:")
    c.row_factory = sqlite3.Row
    db.run(c, db.SCHEMA)
    g = two_pass(11, 12)
    c.execute("INSERT INTO images (sha256, size, mtime_ns, path, graph_json, gen_sig) VALUES ('a', 1, 1, '/a.png', ?, 'old')", (json.dumps(g),))
    c.execute("INSERT INTO queue (id, position, state, graph, profile) VALUES ('j', 1, 'done', ?, 0)", (json.dumps(g),))
    c.execute("INSERT INTO submissions (prompt_id, gen_sig) VALUES ('j', 'old')")
    importlib.import_module("app.migrations.0043_idle_seeds").up(c)
    new = workflow.signature(two_pass(11, 99))
    assert c.execute("SELECT gen_sig FROM images").fetchone()[0] == new == c.execute("SELECT gen_sig FROM submissions").fetchone()[0]


def test_templates_give_an_idle_sampler_seed_0_fixed():
    ui = {"nodes": [{"type": "KSamplerAdvanced", "widgets_values": ["enable", 101, "randomize", 4, 1, "euler", "simple", 0, 2, "enable"]}],
          "definitions": {"subgraphs": [{"nodes": [
              {"type": "KSamplerAdvanced", "widgets_values": ["disable", 102, "randomize", 4, 1, "euler", "simple", 2, 10000, "disable"]},
              {"type": "SamplerCustom", "widgets_values": [False, 77, "increment", 1]}]}]}}
    workflow.quiet_idle_seeds(ui)
    assert ui["nodes"][0]["widgets_values"][1:3] == [101, "randomize"]
    assert [n["widgets_values"][1:3] for n in ui["definitions"]["subgraphs"][0]["nodes"]] == [[0, "fixed"], [0, "fixed"]]


def test_a_template_is_served_with_its_idle_seeds_quieted():
    from app.routes import canvas
    body = canvas._quieted(b'{"nodes": [{"type": "KSamplerAdvanced", "widgets_values": ["disable", 5, "increment", 4]}]}')
    assert b'"widgets_values": ["disable", 0, "fixed", 4]' in body
    assert canvas._quieted(b"[1, 2]") == b"[1, 2]"


def test_passes_are_found_in_order_and_the_first_one_has_the_seed():
    g = two_pass()
    g["9"] = g.pop("5")  # the first pass with the higher number
    g["6"]["inputs"]["latent_image"] = ["9", 0]
    a = Anatomy(g)
    assert a.passes == ["9", "6"] and a.slots["seed"].node == "9" and not a.warnings and not a.plain


def test_each_pass_has_its_own_settings_and_the_whole_its_steps_and_switch():
    g = two_pass()
    g["10"] = {"class_type": "ModelSamplingSD3", "inputs": {"model": ["1", 0], "shift": 8.0}}
    g["6"]["inputs"]["model"] = ["10", 0]
    a = Anatomy(g)
    assert {"steps", "switch", "sampler@1", "cfg@2", "shift@2", "seed"} <= a.free and "shift@1" not in a.free and "cfg" not in a.free
    assert (a.value("steps"), a.value("switch"), a.value("shift@2")) == (4, 2, 8.0)
    out = workflow.build(g, settings={"steps": 8, "switch": 3, "cfg@2": 3.5, "scheduler@1": "beta"}, anatomy=a)
    assert {k: out["5"]["inputs"][k] for k in ("steps", "end_at_step", "cfg", "scheduler")} == {"steps": 8, "end_at_step": 3, "cfg": 1, "scheduler": "beta"}
    assert {k: out["6"]["inputs"][k] for k in ("steps", "start_at_step", "end_at_step", "cfg", "scheduler")} == \
        {"steps": 8, "start_at_step": 3, "end_at_step": 10000, "cfg": 3.5, "scheduler": "simple"}
    info = Anatomy(out).pass_info()
    assert [(p["start"], p["end"], p["noise"]) for p in info] == [(0, 3, True), (3, 8, False)]


def test_a_last_pass_ending_at_the_last_step_keeps_doing_so():
    g = two_pass()
    g["6"]["inputs"]["end_at_step"] = 4
    out = workflow.build(g, settings={"steps": 6})
    assert out["6"]["inputs"]["end_at_step"] == 6


def test_a_switch_outside_the_steps_is_refused():
    import pytest
    for s in ({"switch": 0}, {"switch": 4}, {"steps": 2}):
        with pytest.raises(ValueError, match="second pass"):
            workflow.build(two_pass(), settings=s)


def two_prompts():
    """Two passes, each with its own prompt (Basics > Two passes)."""
    g = two_pass()
    g["6"]["inputs"]["add_noise"] = "enable"
    g["12"] = {"class_type": "CLIPTextEncode", "_meta": {"title": "Second pass prompt"}, "inputs": {"clip": ["1", 1], "text": "waves, golden hour"}}
    g["13"] = {"class_type": "CLIPTextEncode", "_meta": {"title": "Second pass negative prompt"}, "inputs": {"clip": ["1", 1], "text": "dull"}}
    g["2"]["_meta"] = {"title": "First pass prompt"}
    g["6"]["inputs"]["positive"], g["6"]["inputs"]["negative"] = ["12", 0], ["13", 0]
    return g


def test_every_prompt_is_found_by_name_and_the_others_are_settings_a_task_may_change():
    from app.comfymeta import parse_graph
    a = Anatomy(two_prompts())
    assert [p["label"] for p in a.prompts] == ["First pass", "Second pass"]
    assert {"text:12.text", "text:13.text"} <= a.free and "text:2.text" not in a.free  # the main prompt has its own fields
    assert [(p["label"], p["positive"], p["negative"]) for p in parse_graph(two_prompts())["prompts"]] == \
        [("First pass", "waves on a beach", "blurry"), ("Second pass", "waves, golden hour", "dull")]
    out = workflow.build(two_prompts(), settings={"text:12.text": "storm clouds", "text:13.text": ""})
    assert (out["12"]["inputs"]["text"], out["13"]["inputs"]["text"], out["2"]["inputs"]["text"]) == ("storm clouds", "", "waves on a beach")
    assert parse_graph(two_pass())["prompts"] == []  # one prompt: nothing more to show


def test_jobs_that_differ_in_any_prompt_have_different_prompt_hashes():
    """Two passes (or a video in parts) with the same first prompt and a different second one: two prompts, two rows."""
    from app.comfymeta import parse_graph, prompt_hash
    a, b = two_prompts(), two_prompts()
    b["12"]["inputs"]["text"] = "storm clouds"
    assert parse_graph(a)["prompt_hash"] != parse_graph(b)["prompt_hash"]
    one = two_pass()  # one prompt: the hash as it always was
    assert parse_graph(one)["prompt_hash"] == prompt_hash({"text": "waves on a beach"}, {"text": "blurry"})
