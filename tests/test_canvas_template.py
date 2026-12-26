"""app/canvas_template.py: a job opened on the canvas as the template it was made from, with the job's values."""
import copy
import gzip
import json
import random
import time
from pathlib import Path

from app import canvas
from app import canvas_template as ct

ROOT = Path(__file__).parent.parent
DEFS = json.loads(gzip.decompress((ROOT / "tests" / "fixtures" / "engine_object_info.json.gz").read_bytes())).get


def _changed(job: dict) -> dict:
    """The job with every value of its own changed, as New task changes them (a seed, a prompt, a size, a switch)."""
    job = copy.deepcopy(job)
    for node in job.values():
        for name, v in node["inputs"].items():
            if ct._is_link(v):
                continue
            if isinstance(v, bool):
                node["inputs"][name] = not v
            elif isinstance(v, int):
                node["inputs"][name] = v + 1
            elif isinstance(v, float):
                node["inputs"][name] = round(v + 0.25, 4)
            elif isinstance(v, str) and name in ("text", "prompt", "value", "string"):
                node["inputs"][name] = v + " changed"
    return job


def test_every_shipped_template_takes_back_the_values_of_a_job_made_from_it():
    """Whatever New task changes in a template's job, the template with those values makes that job again: the job
    opens as the template's few boxes, not as every node laid out."""
    seen = 0
    for f in sorted((ROOT / "templates").rglob("*.json")):
        wf = json.loads(f.read_text())
        if not isinstance(wf.get("nodes"), list):
            continue
        job = _changed(canvas.to_api(wf, DEFS, random.Random(0)))
        out = ct.fill(wf, job, DEFS)
        assert out is not None, f.name
        again = canvas.to_api(out, DEFS, random.Random(0))
        assert {k: n["inputs"] for k, n in again.items()} == {k: n["inputs"] for k, n in job.items()}, f.name
        assert len(out["nodes"]) == len(wf["nodes"]), f.name  # the template's own boxes
        seen += 1
    assert seen > 50


def test_a_value_inside_one_of_several_boxes_that_share_a_subgraph_is_that_boxs_alone():
    from tools import templates as builder
    _, wf = builder.build("video/h3_long_video", DEFS, parts=3)
    job = canvas.to_api(wf, DEFS, random.Random(0))
    shared = [k for k, n in job.items() if ":" in k and any(not ct._is_link(v) and isinstance(v, (int, float)) and not isinstance(v, bool) for v in n["inputs"].values())]
    if not shared:  # (a template whose boxes hold no number of their own: nothing to tell apart)
        return
    k = shared[0]
    name = next(a for a, v in job[k]["inputs"].items() if not ct._is_link(v) and isinstance(v, (int, float)) and not isinstance(v, bool))
    job[k]["inputs"][name] += 3
    out = ct.fill(wf, job, DEFS)
    assert out is not None
    assert {a: n["inputs"] for a, n in canvas.to_api(out, DEFS, random.Random(0)).items()} == {a: n["inputs"] for a, n in job.items()}


def test_a_job_no_template_makes_is_not_given_as_one():
    wf = json.loads((ROOT / "templates" / "Video" / "h3_long_video.json").read_text())
    job = canvas.to_api(wf, DEFS, random.Random(0))
    more = {**job, "9999": {"class_type": "LoraLoaderModelOnly", "inputs": {"lora_name": "x.safetensors", "strength_model": 1.0}}}
    assert ct.fill(wf, more, DEFS) is None                       # a node added since (a LoRA)
    k = next(iter(job))
    other = {**job, k: {**job[k], "class_type": "SomethingElse"}}
    assert ct.fill(wf, other, DEFS) is None                      # a node swapped
    unsaid = copy.deepcopy(job)
    unsaid[k]["inputs"]["no_such_input"] = 5
    assert ct.fill(wf, unsaid, DEFS) is None                     # a value the template has no place for


def test_the_template_of_a_job_is_found_from_the_job_alone(tmp_path, monkeypatch):
    from app import templates
    from tools import templates as builder
    monkeypatch.setattr(templates, "roots", lambda: {"shelf": ("ComfyShelf", [ROOT / "templates"])})
    monkeypatch.setattr(ct, "_KNOWN", {})
    t = time.time()
    _, wf = builder.build("video/ltx25_long_video", DEFS, parts=12)   # not the number of parts the file ships with
    flat = canvas.to_api(wf, DEFS, random.Random(0))
    job = _changed(flat)
    out = ct.of_job(job, DEFS)
    first = time.time() - t
    assert out is not None and len(out["nodes"]) < len(job) / 4       # a few boxes, for hundreds of nodes
    assert len(canvas.to_workflow(job, DEFS)["nodes"]) == len(job)    # (laid out flat: every one of them)
    t = time.time()
    assert ct.of_job(_changed(job), DEFS) is not None
    assert time.time() - t < max(1.0, first)                          # the templates are read once
    assert ct.of_job({"1": {"class_type": "KSampler", "inputs": {}}}, DEFS) is None


def test_a_job_is_found_by_working_out_the_few_templates_that_can_make_it(monkeypatch):
    """The first job opened after a start waited for every template, in every number of parts, to be worked out: seconds."""
    from app import templates
    monkeypatch.setattr(ct, "_KNOWN", {})
    made, real = [], ct._jobs
    monkeypatch.setattr(ct, "_jobs", lambda path, defs: made.append(path) or real(path, defs))
    every = [t["path"] for g in templates.index() for t in g["templates"]]
    path = next(p for p in every if p.endswith("wan22_long_video_svi.json"))
    wf = json.loads(templates.file(path).read_text())
    parts = wf["extra"]["shelf"]["choose_parts"]
    job = canvas.to_api(ct._built(wf, parts["max"], DEFS), DEFS, random.Random(0))
    assert ct._find(job, lambda t: None) is None  # the engine is not up yet...
    assert ct._find(job, DEFS) == (path, parts["max"])  # ...and that is not remembered as "no template makes it"
    assert path in made and len(set(made)) <= 6, made


def test_a_job_has_no_kind_of_node_its_template_does_not(monkeypatch):
    """What the search leaves out by: true of every template, in every number of parts."""
    from app import templates
    monkeypatch.setattr(ct, "_KNOWN", {})
    for t in (t for g in templates.index() for t in g["templates"]):
        kinds = ct._known(t["path"])["kinds"]
        for sign in ct._jobs(t["path"], DEFS):
            assert {k for _, k in sign} <= kinds, t["path"]
