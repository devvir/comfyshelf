import json
import os
import time

import pytest

from app import comfy, db, generate, jobqueue, scanner, workflow
from tests.fake_comfy import FakeComfy
from tests.samples import graph, make_demo


# ---------------------------------------------------------------- graph edits and signatures
def test_signature_ignores_titles_and_prefix_but_not_seed():
    g = graph(seed=5)
    a = workflow.signature(g)
    g2 = json.loads(json.dumps(g))
    g2["20"]["inputs"]["filename_prefix"] = "other"
    g2["18"]["_meta"] = {"title": "my sampler"}
    assert workflow.signature(g2) == a
    assert workflow.signature(workflow.build(g, seed=6)) != a
    assert workflow.signature(workflow.build(g, seed=5)) == a


def test_signature_ignores_node_numbers_and_how_numbers_are_written():
    """The same job written by two routes (an image's workflow, a queued job's; a number as 1 or 1.0) is one job."""
    g = graph(seed=5)
    a = workflow.signature(g)
    renum = {k: str(int(k) + 100) for k in g}
    def moved(v):
        return [renum[v[0]], v[1]] if isinstance(v, list) and len(v) == 2 and v[0] in renum else v
    g2 = {renum[k]: {**n, "inputs": {i: moved(v) for i, v in n.get("inputs", {}).items()}} for k, n in g.items()}
    assert workflow.signature(g2) == a
    g3 = json.loads(json.dumps(g))
    k = next(n for n, x in g3.items() if "cfg" in x.get("inputs", {}))
    g3[k]["inputs"]["cfg"] = float(g3[k]["inputs"]["cfg"])
    g3[k]["inputs"]["steps"] = float(g3[k]["inputs"]["steps"])
    assert workflow.signature(g3) == a
    saver = {"class_type": "Image Save", "inputs": {"images": [k, 0], "filename_prefix": "x"}}  # another node pack's save node
    assert workflow.signature(jobqueue.in_space({**g, "90": saver}, "root")) == workflow.signature(jobqueue.in_space({**g, "91": saver}, "root"))
    g3[k]["inputs"]["cfg"] = g3[k]["inputs"]["cfg"] + 0.5
    assert workflow.signature(g3) != a


def test_build_changes_settings():
    g = workflow.build(graph(), seed=42, model="sdxl_base.safetensors", settings={"cfg": 4.5, "steps": 30, "sampler": "dpmpp_2m", "scheduler": "karras"})
    ks = g["18"]["inputs"]
    assert (ks["seed"], ks["cfg"], ks["steps"], ks["sampler_name"], ks["scheduler"]) == (42, 4.5, 30, "dpmpp_2m", "karras")
    assert g["1"]["inputs"]["ckpt_name"] == "sdxl_base.safetensors"


def test_seed_from_a_seed_node():
    g = workflow.build(graph(seed_node=True, advanced=True), seed=77)
    assert g["30"]["inputs"]["value"] == 77 and g["18"]["inputs"]["noise_seed"] == ["30", 0]


def test_loras_removed_added_and_their_strengths():
    g = graph()
    a = workflow.loras_of(workflow.Anatomy(g))
    assert [(l["name"], l["strength"]) for l in a] == [("dmd2_sdxl_4step_lora_fp16.safetensors", 1.0)]
    assert workflow.build(g, loras=[{"name": a[0]["name"], "strength": 1, "clip": None}]) == workflow.build(g)  # as it is: untouched
    off = workflow.build(g, loras=[])
    assert "100" not in off and off["6"]["inputs"]["model"] == ["1", 0]   # the chain skips the removed LoRA
    on = workflow.build(off, loras=[{"name": "x.safetensors", "strength": 0.8}])  # the model only
    new = [k for k, n in on.items() if n["class_type"] == "LoraLoaderModelOnly"]
    assert len(new) == 1 and on["6"]["inputs"]["model"] == [new[0], 0] and on[new[0]]["inputs"] == {"model": ["1", 0], "lora_name": "x.safetensors", "strength_model": 0.8}
    # with a clip strength, in a checkpoint's workflow: the text encoders read through the LoRA too
    both = workflow.build(off, loras=[{"name": "x.safetensors", "strength": 0.8, "clip": 0.5}, {"name": "y.safetensors", "strength": 1, "clip": 1}])
    ls = workflow.loras_of(workflow.Anatomy(both))
    assert [(l["name"], l["strength"], l["clip"]) for l in ls] == [("x.safetensors", 0.8, 0.5), ("y.safetensors", 1.0, 1.0)]
    x, y = ls[0]["node"], ls[1]["node"]
    assert both[x]["class_type"] == "LoraLoader" and both[x]["inputs"]["clip"] == ["1", 1] and both[y]["inputs"]["clip"] == [x, 1]
    assert both["6"]["inputs"]["model"] == [y, 0]
    encoders = [n for n in both.values() if "CLIPTextEncode" in n["class_type"]]
    assert encoders and all(n["inputs"]["clip"] == [y, 1] for n in encoders)
    # a strength changed in place, one removed: the other keeps its node
    less = workflow.build(both, loras=[{"name": "y.safetensors", "strength": 0.6, "clip": 0.4}])
    assert x not in less and less[y]["inputs"]["strength_model"] == 0.6 and less[y]["inputs"]["strength_clip"] == 0.4 and less[y]["inputs"]["clip"] == ["1", 1]


def test_seed_spec():
    assert generate.parse_seed_spec("3, 1-2, 2, 10-8") == [3, 1, 2, 8, 9, 10]
    with pytest.raises(generate.GenError):
        generate.parse_seed_spec("1-x")


# ---------------------------------------------------------------- plan / submit / refresh against a fake ComfyUI
@pytest.fixture
def env(tmp_path):
    root = tmp_path / "images"
    make_demo(root)
    old = time.time() - 3600
    for p in root.rglob("*.png"):
        os.utime(p, (old, old))
    db._local.__dict__.clear()
    db.init(tmp_path / "t.sqlite")
    scanner.scan([root], [], log=lambda *_: None)
    fc = FakeComfy(root / "output", run_seconds=0.05)
    srv = fc.serve()
    client = comfy.Client(f"http://127.0.0.1:{srv.server_address[1]}")
    yield root, fc, client
    srv.shutdown()


def _template(seed=123456):
    c = db.connect()
    return c.execute("SELECT * FROM images WHERE seed=? AND model='juggernautXL_ragnarok' AND cfg=1.0 AND positive LIKE '%cafe%'", (seed,)).fetchone()


def test_plan_skips_seeds_that_exist(env):
    c = db.connect()
    row = _template()
    p = generate.plan(c, row, {"seed_mode": "list", "seed_spec": "123456, 987654, 5"})
    assert p["exist"] == [123456, 987654] and [j["seed"] for j in p["send"]] == [5]
    # a different cfg makes them new jobs
    p = generate.plan(c, row, {"seed_mode": "list", "seed_spec": "123456, 987654", "settings": {"cfg": 2.0}})
    assert p["exist"] == [] and len(p["send"]) == 2


def test_next_n_keeps_counting_past_existing(env):
    c = db.connect()
    row = _template()
    p = generate.plan(c, row, {"seed_mode": "next", "count": 3})
    assert [j["seed"] for j in p["send"]] == [123457, 123458, 123459]
    r = generate.plan(c, row, {"seed_mode": "random", "count": 5})
    assert len(r["send"]) == 5 and len({j["seed"] for j in r["send"]}) == 5


def test_submit_then_queued_then_done_then_scanned(env):
    root, fc, client = env
    c = db.connect()
    row = _template()
    res = generate.submit(c, row, {"seed_mode": "list", "seed_spec": "1-3, 123456"}, client)
    jobqueue.tick(db.connect(), client)  # the queue's worker, woken by the new jobs
    assert res["sent"] == 3 and res["skipped"] == 1 and len(fc.received) == 1  # queued here; the engine gets one at a time
    # the same request again: everything is queued or done already
    again = generate.plan(c, row, {"seed_mode": "list", "seed_spec": "1-3"})
    assert again["send"] == [] and sorted(again["queued"]) == [1, 2, 3]
    for _ in range(100):
        jobqueue.tick(c, client)  # as the queue's worker does
        st = generate.refresh(c)
        if st["ours"] == 0:
            break
        time.sleep(0.05)
    assert c.execute("SELECT COUNT(*) FROM submissions WHERE status='done'").fetchone()[0] == 3
    s = scanner.scan([root], [], log=lambda *_: None)
    assert s["new"] == 3
    # the new images carry the same signatures as the jobs that made them
    sigs = {r[0] for r in c.execute("SELECT gen_sig FROM submissions")}
    assert sigs <= {r[0] for r in c.execute("SELECT gen_sig FROM images")}
    assert generate.plan(c, row, {"seed_mode": "list", "seed_spec": "1-3"})["exist"] == [1, 2, 3]


def test_dmd2_off_from_template_and_on_needs_comfy(env):
    root, fc, client = env
    c = db.connect()
    row = _template()
    p = generate.plan(c, row, {"seed_mode": "list", "seed_spec": "9", "loras": [], "settings": {"cfg": 5.0, "steps": 30}}, client)
    g = p["send"][0]["graph"]
    assert not any("dmd2" in str(n["inputs"].get("lora_name", "")) for n in g.values())
    norow = c.execute("SELECT * FROM images WHERE lora_names='' AND has_meta=1").fetchone()
    p = generate.plan(c, norow, {"seed_mode": "list", "seed_spec": "9", "loras": [{"name": "dmd2_sdxl_4step_lora_fp16.safetensors", "strength": 1}]}, client)
    assert any("dmd2" in str(n["inputs"].get("lora_name", "")) for n in p["send"][0]["graph"].values())


def test_comfy_rejection_is_reported(env):
    root, fc, client = env
    fc.reject = {"error": {"message": "Prompt outputs failed validation"}, "node_errors": {"1": {"class_type": "CheckpointLoaderSimple", "errors": [{"message": "Value not in list", "details": "ckpt_name: 'x' not in [...]"}]}}}
    res = generate.submit(db.connect(), _template(), {"seed_mode": "list", "seed_spec": "77"}, client)
    jobqueue.tick(db.connect(), client)  # the queue's worker, woken by the new jobs
    assert res["sent"] == 1 and not res["failed"]  # queued: queueing asks the engine nothing
    r = db.connect().execute("SELECT state, error FROM queue").fetchone()
    assert r["state"] == "failed" and "Value not in list" in r["error"]  # handed over by the worker, refused: failed in the Queue, with why


def test_template_info_lists_options(env):
    root, fc, client = env
    info = generate.template_info(db.connect(), _template(), client)
    sched = next(s for s in info["settings"] if s["key"] == "scheduler")
    assert info["comfy"]["ok"] and "karras" in sched["options"] and info["loras"] == [{"name": "dmd2_sdxl_4step_lora_fp16.safetensors", "strength": 1.0, "clip": None, "needed": False}]
    assert info["lora_suggested"] == [{"label": "DMD2", "file": "dmd2_sdxl_4step_lora_fp16.safetensors", "strength": 1.0}] and info["lora_clip"]
    assert "dmd2_sdxl_4step_lora_fp16.safetensors" in info["lora_names"]
    assert info["family"] == "sdxl" and info["models"][0]["label"] == "SDXL" and info["workflow"] == "own"
    assert {s["key"] for s in info["settings"]} == {"sampler", "scheduler", "cfg", "steps"}
    dead = generate.template_info(db.connect(), _template(), comfy.Client("http://127.0.0.1:9"))
    assert not dead["comfy"]["ok"] and "not reachable" in dead["comfy"]["error"]
    assert dead["comfy"]["starting"]  # nothing listens on the port: the engine's machine is there, ComfyUI isn't up yet
    gone = generate.template_info(db.connect(), _template(), comfy.Client("http://no-such-host.invalid:9"))
    assert not gone["comfy"]["ok"] and not gone["comfy"]["starting"]  # no machine at all: down, not starting


def test_front_of_queue_keeps_seed_order(env):
    root, fc, client = env
    c = db.connect()
    fc.run_seconds = 0.5
    row = _template()
    generate.submit(c, row, {"seed_mode": "list", "seed_spec": "500-502"}, client)      # tail
    jobqueue.tick(db.connect(), client)  # the queue's worker, woken by the new jobs
    time.sleep(0.1)                                                                       # 500 starts running
    generate.submit(c, row, {"seed_mode": "list", "seed_spec": "900-902", "front": True}, client)
    jobqueue.tick(db.connect(), client)  # the queue's worker, woken by the new jobs
    order = [json.loads(r["graph"])["18"]["inputs"]["seed"] for r in jobqueue.waiting(c)]
    assert order == [900, 901, 902, 501, 502]


def test_same_seed_with_other_settings(env):
    c = db.connect()
    row = _template()
    assert generate.plan(c, row, {"seed_mode": "same"})["exist"] == [123456]           # unchanged: already there
    p = generate.plan(c, row, {"seed_mode": "same", "settings": {"cfg": 1.5}})
    assert [j["seed"] for j in p["send"]] == [123456]


def test_running_task_as_template_and_cancel(env):
    root, fc, client = env
    c = db.connect()
    fc.run_seconds = 3
    generate.submit(c, _template(), {"seed_mode": "list", "seed_spec": "4000"}, client)
    jobqueue.tick(db.connect(), client)  # the queue's worker, woken by the new jobs
    for _ in range(50):
        if fc.running:
            break
        time.sleep(0.05)
    pid = jobqueue.running(c)["id"]
    assert fc.running[0] == pid
    row = generate.task_row(c, pid)
    info = generate.template_info(c, row, client)
    assert info["seed"] == 4000 and info["task_id"] == pid and info["image_id"] is None
    p = generate.plan(c, row, {"seed_mode": "same", "settings": {"cfg": 2.5}})
    assert [j["seed"] for j in p["send"]] == [4000]
    client.interrupt(pid)
    for _ in range(100):
        if fc.running is None:
            break
        time.sleep(0.05)
    assert fc.running is None
    jobqueue.tick(c, client)
    assert c.execute("SELECT status FROM submissions WHERE prompt_id=?", (pid,)).fetchone()[0] == "error"
    assert generate.task_row(c, pid)["graph_json"]  # still readable: the queue keeps finished jobs


def test_options_sorts_files_ignoring_case():
    class C(comfy.Client):
        def combo(self, node, field):
            return {"ckpt_name": ["juggernaut.safetensors", "Animagine.safetensors", "cyberrealistic.safetensors"],
                    "lora_name": ["b.safetensors", "A.safetensors"], "sampler_name": ["euler", "dpmpp_2m"]}.get(field, [])
    o = C("http://x").options()
    assert o["checkpoints"] == ["Animagine.safetensors", "cyberrealistic.safetensors", "juggernaut.safetensors"]
    assert o["loras"] == ["A.safetensors", "b.safetensors"] and o["samplers"] == ["euler", "dpmpp_2m"]  # ComfyUI's order


# ---------------------------------------------------------------- enhance
def test_enhance_keeps_the_prompt_and_chains():
    from app import comfymeta, enhance
    from tests.fake_comfy import FACE_DETAILER
    src = graph()
    spec = {"FaceDetailer": {"name": "FaceDetailer", "input": {"required": FACE_DETAILER}}}
    face = enhance.build(src, "face", "shelf-a.png", (832, 1216), {"steps": {"face": {"detector": "bbox/face_yolov8m.pt"}}}, spec)
    fd = next(n["inputs"] for n in face.values() if n["class_type"] == "FaceDetailer")
    assert fd["denoise"] == 0.3 and fd["seed"] == 123456 and fd["steps"] == 8 and fd["guide_size"] == 1024 and fd["max_size"] == 1024
    assert fd["wildcard"] == "" and fd["sam_detection_hint"] == "center-1" and fd["cycle"] == 1  # ComfyUI's defaults
    kinds = {n["class_type"] for n in face.values()}
    assert "KSampler" not in kinds and "EmptyLatentImage" not in kinds and "LoadImage" in kinds  # the old start is gone
    m0, m1 = comfymeta.parse_graph(src), comfymeta.parse_graph(face)
    assert m1["prompt_hash"] == m0["prompt_hash"] and m1["loras"] == m0["loras"] and m1["model"] == m0["model"] and m1["denoise"] == 0.3
    tex = enhance.build(face, "textures", "shelf-b.png", (832, 1216), {"seed": 7, "steps": {"textures": {"upscaler": None}}})  # an enhanced image again
    ks = next(n["inputs"] for n in tex.values() if n["class_type"] == "KSampler")
    scale = next(n["inputs"] for n in tex.values() if n["class_type"] == "ImageScale")
    assert ks["seed"] == 7 and ks["denoise"] == 0.35 and (scale["width"], scale["height"]) == (1248, 1824)
    assert "ImageUpscaleWithModel" not in {n["class_type"] for n in tex.values()}  # no upscaler: a plain resize
    one = enhance.build(src, "textures", "x.png", (832, 1216), {"steps": {"textures": {"scale": 1, "upscaler": "4x.pth"}}})
    kinds = {n["class_type"] for n in one.values()}
    assert "ImageScale" not in kinds and "ImageUpscaleWithModel" not in kinds and "KSampler" in kinds  # 1×: the pass alone
    assert comfymeta.parse_graph(tex)["prompt_hash"] == m0["prompt_hash"]
    with pytest.raises(generate.GenError):  # a node needing an input we can't give: say so, don't send it broken
        enhance.build(src, "face", "x.png", (8, 8), {"steps": {"face": {"detector": "d"}}}, {"FaceDetailer": {"input": {"required": {"hook": ["DETAILER_HOOK"]}}}})
    both = enhance.build(src, "all", "x.png", (832, 1216), {"steps": {"face": {"detector": "d"}, "textures": {"denoise": 0.2}}}, spec)
    fd = next(k for k, n in both.items() if n["class_type"] == "FaceDetailer")
    up = next(n["inputs"] for n in both.values() if n["class_type"] == "ImageScale")
    ks = next(n["inputs"] for n in both.values() if n["class_type"] == "KSampler")
    assert up["image"] == [fd, 0] and ks["denoise"] == 0.2  # face first, its image into the textures pass
    sampling = {"sampler_name": "dpmpp_2m", "scheduler": "karras", "steps": 25, "cfg": 5.0}
    other = enhance.build(src, "all", "x.png", (832, 1216), {"model": "SDXL/base.safetensors", "sampling": sampling, "loras": [{"name": "detail.safetensors", "strength": 0.5}],
                                                               "steps": {"face": {"detector": "d"}}}, spec)
    kinds = [n["class_type"] for n in other.values()]
    assert kinds.count("CheckpointLoaderSimple") == 1 and kinds.count("LoraLoader") == 1 and "LoraLoaderModelOnly" not in kinds  # only the enhance model's
    ck = next(k for k, n in other.items() if n["class_type"] == "CheckpointLoaderSimple")
    assert other[ck]["inputs"]["ckpt_name"] == "SDXL/base.safetensors"
    fd = next(n["inputs"] for n in other.values() if n["class_type"] == "FaceDetailer")
    ks = next(n["inputs"] for n in other.values() if n["class_type"] == "KSampler")
    lo = next(k for k, n in other.items() if n["class_type"] == "LoraLoader")
    assert other[lo]["inputs"]["model"] == [ck, 0] and other[lo]["inputs"]["strength_model"] == 0.5
    for s in (fd, ks):
        assert s["model"] == [lo, 0] and s["seed"] == 123456 and (s["sampler_name"], s["scheduler"], s["steps"], s["cfg"]) == ("dpmpp_2m", "karras", 25, 5.0)
    m2 = comfymeta.parse_graph(other)
    assert m2["prompt_hash"] == m0["prompt_hash"] and m2["model"] == "base" and [l["short"] for l in m2["loras"]] == ["detail"]


def test_plan_says_what_comfyui_would_refuse(env):
    """A job ComfyUI can't run is refused while planning, with the reason, before anything is queued."""
    root, fc, client = env
    from tests import fake_comfy
    c = db.connect()
    saved = list(fake_comfy.OPTIONS["CheckpointLoaderSimple"]["ckpt_name"])
    fake_comfy.OPTIONS["CheckpointLoaderSimple"]["ckpt_name"].remove("juggernautXL_ragnarok.safetensors")
    try:
        with pytest.raises(generate.GenError, match="ckpt_name juggernautXL_ragnarok.safetensors isn't in ComfyUI"):
            generate.plan(c, _template(), {"seed_mode": "list", "seed_spec": "5"}, client)
        assert not fc.received
    finally:
        fake_comfy.OPTIONS["CheckpointLoaderSimple"]["ckpt_name"][:] = saved


def test_loras_of_a_new_task_added_to_its_own_or_in_their_place(env):
    root, fc, client = env
    c = db.connect()
    row = _template()
    have = "dmd2_sdxl_4step_lora_fp16.safetensors"
    names = lambda p: [l["name"] for l in workflow.loras_of(workflow.Anatomy(p["send"][0]["graph"]))]
    same = generate.plan(c, row, {"seed_mode": "list", "seed_spec": "41", "loras": [{"name": have, "strength": 1.0}]}, client)
    assert "loras" not in same["edits"]  # as the image has them: nothing changed
    other = client.options()["loras"][0]
    add = generate.plan(c, row, {"seed_mode": "list", "seed_spec": "41", "loras": [{"name": other, "strength": 0.7}], "loras_mode": "add"}, client)
    assert set(names(add)) == {have, other} if other != have else names(add) == [have]
    with pytest.raises(generate.GenError, match="does not have this LoRA: nope"):
        generate.plan(c, row, {"seed_mode": "list", "seed_spec": "41", "loras": [{"name": "nope.safetensors", "strength": 1}]}, client)


def test_a_job_has_one_state_written_when_it_ends(env):
    """What was sent takes its end in the same change as the queue's: no later look brings the two together."""
    root, fc, client = env
    c = db.connect()
    res = generate.submit(c, _template(), {"seed_mode": "list", "seed_spec": "501-503"}, client)
    jobqueue.tick(db.connect(), client)  # the queue's worker, woken by the new jobs
    assert res["sent"] == 3
    state = lambda: sorted(r[0] for r in c.execute(f"SELECT status FROM submissions WHERE prompt_id IN ({','.join('?' * 3)})", res["prompt_ids"]))
    assert state() == ["queued"] * 3
    assert jobqueue.clear(c) == 2  # the two waiting ones; the third is with the engine
    assert state() == ["error", "error", "queued"]
    for _ in range(100):
        jobqueue.tick(c, client)
        if not jobqueue.busy(c):
            break
        time.sleep(0.05)
    assert state() == ["done", "error", "error"]


def test_a_lora_follows_a_link_written_with_a_number_and_reads_a_wired_strength():
    """A graph from another tool may name a link's node by number, and wire a LoRA's strength from a node that holds it."""
    from app import workflow
    from app.anatomy import Anatomy
    from app.graph import Graph
    g = {"1": {"class_type": "UNETLoader", "inputs": {"unet_name": "m.safetensors"}},
         "2": {"class_type": "KSampler", "inputs": {"model": [1, 0], "seed": 1, "steps": 4, "cfg": 1.0, "sampler_name": "euler", "scheduler": "simple", "denoise": 1.0}}}
    graph = Graph(g)
    new = workflow.add_lora(graph, "1", "detail.safetensors", 0.6)
    assert graph.nodes["2"]["inputs"]["model"] == [new, 0]  # the sampler reads the LoRA, not the loader past it
    g = {"1": {"class_type": "UNETLoader", "inputs": {"unet_name": "m.safetensors"}},
         "5": {"class_type": "PrimitiveFloat", "inputs": {"value": 0.4}},
         "3": {"class_type": "LoraLoaderModelOnly", "inputs": {"model": ["1", 0], "lora_name": "detail.safetensors", "strength_model": ["5", 0]}},
         "2": {"class_type": "KSampler", "inputs": {"model": ["3", 0], "seed": 1, "steps": 4, "cfg": 1.0, "sampler_name": "euler", "scheduler": "simple", "denoise": 1.0}}}
    assert [l["strength"] for l in workflow.loras_of(Anatomy(g))] == [0.4]


def test_a_list_of_seeds_is_built_once_and_reseeded():
    """reseeded() gives what build() gives for each seed, edits and LoRAs included, and leaves the first alone."""
    from tests.samples import graph as sample
    g = sample(seed=5)
    edits = {"settings": {"cfg": 3.5, "steps": 12}, "prompt": {"positive": {"text": "a bar at night"}}}
    first = workflow.build(g, seed=1, **edits)
    kept = json.dumps(first, sort_keys=True)
    many = workflow.reseeded(first, [1, 2, 99])
    assert many == [workflow.build(g, seed=s, **edits) for s in (1, 2, 99)]
    assert json.dumps(first, sort_keys=True) == kept
    assert len({workflow.signature(x) for x in many}) == 3


def test_a_kept_answer_is_given_at_once_and_asked_for_again(tmp_path):
    """What the engine offers, once known, never holds a caller up: past its time it is still given, and fetched
    again behind the scenes."""
    import time
    fc = FakeComfy(tmp_path / "out")
    srv = fc.serve()
    client = comfy.Client(f"http://127.0.0.1:{srv.server_address[1]}")
    try:
        assert client.node("KSampler") is not None
        asked = []
        real = client._req
        client._req = lambda m, p, *a, **k: (asked.append(p), time.sleep(0.3), real(m, p, *a, **k))[2]  # an engine slow to answer
        at, v = client._cache["/object_info/KSampler"]
        client._cache["/object_info/KSampler"] = (at - 120, v)  # two minutes old: past its time
        t = time.time()
        assert client.node("KSampler") is not None and time.time() - t < 0.1  # given at once
        for _ in range(40):
            if client._cache["/object_info/KSampler"][0] > at:
                break
            time.sleep(0.05)
        assert asked == ["/object_info/KSampler"] and client._cache["/object_info/KSampler"][0] > at  # and renewed
        t = time.time()
        assert client.node("KSampler", 0) is not None and time.time() - t >= 0.3  # asked now when it must be fresh
    finally:
        srv.shutdown()


def test_signatures_of_a_list_of_seeds_are_each_graphs_own_signature(tmp_path):
    """workflow.signatures works the unchanged part of a graph out once; what it gives is exactly signature() of the
    graph with each seed, for every kind of workflow the samples have."""
    from app import workflow
    from tests.samples import make_demo
    make_demo(tmp_path)
    from app import comfymeta
    seeds, seen = [0, 1, 2, 7, 123456789012345], 0
    for f in sorted(tmp_path.rglob("*.png")):
        g = comfymeta.read_png(f)[0]
        try:
            built = workflow.build(g, seed=1)
            got = workflow.signatures(built, seeds)
        except (ValueError, TypeError, AttributeError):
            continue  # no workflow, or none with a seed to change
        assert got == [workflow.signature(x) for x in workflow.reseeded(built, seeds)], f.name
        assert len(set(got)) == len(seeds)
        seen += 1
    assert seen >= 10


def test_an_enhanced_image_is_described_by_the_workflow_that_makes_it_in_one_go(env, tmp_path):
    """made.py: an image generated from text, then enhanced with another seed and enlarged. The job that made the
    file starts from the upload; the file also carries the workflow that makes it from nothing, and that workflow
    describes it: the original's prompt, model, seed, steps, sampler and size. An enhance of an enhance goes on."""
    from PIL import Image, PngImagePlugin

    from app import arrival, comfymeta, enhance, made
    from app.anatomy import Anatomy
    src = graph()
    m0 = comfymeta.parse_graph(src)
    opts = {"seed": 2, "steps": {"textures": {"upscaler": None, "scale": 1.5}}}
    ran = enhance.build(src, "textures", "shelf-a.png", (832, 1216), opts)
    whole = enhance.build(src, "textures", None, (832, 1216), opts)
    assert made.from_text(src) and not made.from_text(ran) and made.from_text(whole)  # the job loads a picture; the whole workflow loads none
    kinds = [n["class_type"] for n in whole.values()]
    loaded = lambda g: {n["inputs"].get("image") for n in g.values() if n["class_type"] == "LoadImage"}  # noqa: E731
    assert "shelf-a.png" in loaded(ran) and loaded(whole) == loaded(src)  # no upload in it: only the pictures that guided the generation
    assert kinds.count("KSampler") == 2 and "EmptyLatentImage" in kinds and kinds.count("SaveImage") == 1
    a = Anatomy(whole)
    assert a.warnings == [] and whole[a.sampler]["inputs"]["seed"] == m0["seed"]  # two samplers, one after the other: the first describes it
    pass_ = next(n["inputs"] for k, n in whole.items() if n["class_type"] == "KSampler" and k != a.sampler)
    assert pass_["seed"] == 2 and pass_["denoise"] == 0.35  # the pass is all there, with its own seed
    m1, mr = comfymeta.parse_graph(whole), comfymeta.parse_graph(ran)
    same = ("prompt_hash", "model", "seed", "steps", "cfg", "sampler", "scheduler", "denoise")
    assert {k: m1[k] for k in same} == {k: m0[k] for k in same} and m1["loras"] == m0["loras"]
    assert mr["seed"] == 2 and mr["denoise"] == 0.35  # what the job alone would have said: the pass's
    # the file: ComfyUI writes the job it ran; ComfyShelf's text carries the whole workflow, kept beside its labels
    ex = made.in_extra(whole, (832, 1216))
    assert made.of_extra(json.dumps(ex)) == whole and made.of_extra(None) is None and made.of_extra("{}") is None
    assert made.read_extra(ex)[1] == (832, 1216) and made.read_extra(made.in_extra(whole))[1] == (896, 1152)  # the size kept, else the workflow's latent
    info = PngImagePlugin.PngInfo()
    info.add_text("prompt", json.dumps(ran))
    info.add_text("comfyshelf", json.dumps({**ex["extra_pnginfo"]["comfyshelf"], "labels": {"9": {"collection": "kept"}}}))
    Image.new("RGB", (1248, 1824)).save(tmp_path / "enhanced.png", pnginfo=info)
    meta, graph_json, w, h, err, sig = arrival.parse_file(tmp_path / "enhanced.png")
    assert err is None and (w, h) == (1248, 1824) and json.loads(graph_json) == whole and sig == workflow.signature(whole)
    assert {k: meta[k] for k in same} == {k: m0[k] for k in same} and (meta["gen_w"], meta["gen_h"]) == (832, 1216)  # as its original, its size too (the original picture's own)
    # enhanced again, from what it is described by: the workflow grows by a pass, and still begins with the generation
    spec = {"FaceDetailer": {"name": "FaceDetailer", "input": {"required": __import__("tests.fake_comfy", fromlist=["FACE_DETAILER"]).FACE_DETAILER}}}
    again = enhance.build(whole, "face", None, (1248, 1824), {"steps": {"face": {"detector": "bbox/face_yolov8m.pt"}}}, spec)
    kinds = [n["class_type"] for n in again.values()]
    assert kinds.count("KSampler") == 2 and kinds.count("FaceDetailer") == 1 and loaded(again) == loaded(src)
    assert Anatomy(again).warnings == [] and comfymeta.parse_graph(again)["seed"] == m0["seed"]
    fd = next(n["inputs"] for n in again.values() if n["class_type"] == "FaceDetailer")
    assert fd["seed"] == m0["seed"]  # a pass with no seed given takes the picture's own: the generation's
    # a file without the text, or one whose job began from a picture that is not a generation's: its own job, as before
    plain = PngImagePlugin.PngInfo()
    plain.add_text("prompt", json.dumps(ran))
    Image.new("RGB", (1248, 1824)).save(tmp_path / "old.png", pnginfo=plain)
    meta, graph_json, *_ = arrival.parse_file(tmp_path / "old.png")
    assert meta["seed"] == 2 and json.loads(graph_json) == ran and "gen_w" not in meta
    s = Anatomy(src).sampler  # the same workflow starting from a photo: no generation to go back to
    img2img = {**src, "90": {"class_type": "LoadImage", "inputs": {"image": "photo.png"}}, "91": {"class_type": "VAEEncode", "inputs": {"pixels": ["90", 0], "vae": ["1", 2]}},
               s: {**src[s], "inputs": {**src[s]["inputs"], "latent_image": ["91", 0]}}}
    assert not made.from_text(img2img)
    # samplers side by side (not one feeding the other) are still said to be several
    side = {**src, "77": {**src[Anatomy(src).sampler], "inputs": {**src[Anatomy(src).sampler]["inputs"], "seed": 9}}}
    assert Anatomy(side).warnings


def test_a_job_keeps_what_it_carries_for_its_file_beside_the_labels(env):
    """jobqueue._handed: the whole workflow an enhance job carries (made.py) goes to the engine with the labels of the
    moment, neither replacing the other."""
    from app import made
    root, fc, client = env
    c = db.connect()
    whole = graph()
    pid = jobqueue.add(c, graph(), extra=made.in_extra(whole))
    row = dict(c.execute("SELECT * FROM queue WHERE id = ?", (pid,)).fetchone())
    ours = jobqueue._handed(c, row)["extra_pnginfo"]["comfyshelf"]
    assert ours["made"] == whole
    plain = jobqueue.add(c, graph())
    assert "comfyshelf" not in (jobqueue._handed(c, dict(c.execute("SELECT * FROM queue WHERE id = ?", (plain,)).fetchone())).get("extra_pnginfo") or {})


def test_a_split_schedule_offers_its_passes_settings(env):
    """A Wan-style workflow: steps and where the second pass starts for the whole, CFG and the like for each pass."""
    import json as _json
    from tests.test_two_pass import two_pass
    root, fc, client = env
    g = two_pass()
    g["1"]["inputs"]["ckpt_name"] = "juggernautXL_ragnarok.safetensors"
    row = {"id": None, "prompt_id": None, "graph_json": _json.dumps(g)}
    info = generate.template_info(db.connect(), row, client)
    keys = [(s["key"], s.get("of_pass")) for s in info["settings"]]
    assert info["passes"] == 2 and keys[:2] == [("steps", None), ("switch", None)] and ("cfg@2", 2) in keys and ("cfg", None) not in keys
    assert next(s for s in info["settings"] if s["key"] == "sampler@1")["options"]
    p = generate.plan(db.connect(), row, {"seed_mode": "list", "seed_spec": "5", "settings": {"cfg@2": 3.5, "switch": 3}}, client)
    sent = p["send"][0]["graph"]
    assert (sent["6"]["inputs"]["cfg"], sent["5"]["inputs"]["cfg"], sent["5"]["inputs"]["end_at_step"], sent["6"]["inputs"]["start_at_step"]) == (3.5, 1, 3, 3)


def test_a_workflow_with_two_prompts_offers_the_other_one_by_name(env):
    """The main prompt has its own fields; the second pass's words are settings of type text, by prompt, and a change
    to them goes to that node alone."""
    import json as _json
    from tests.test_two_pass import two_prompts
    root, fc, client = env
    g = two_prompts()
    g["1"]["inputs"]["ckpt_name"] = "juggernautXL_ragnarok.safetensors"
    row = {"id": None, "prompt_id": None, "graph_json": _json.dumps(g)}
    info = generate.template_info(db.connect(), row, client)
    texts = [(s["key"], s["prompt"], s["role"], s["value"]) for s in info["settings"] if s["type"] == "text"]
    assert info["prompt_names"] == ["First pass", "Second pass"]
    assert texts == [("text:12.text", "Second pass", "positive", "waves, golden hour"), ("text:13.text", "Second pass", "negative", "dull")]
    p = generate.plan(db.connect(), row, {"seed_mode": "list", "seed_spec": "5", "settings": {"text:12.text": "a storm"}}, client)
    sent = p["send"][0]["graph"]
    assert (sent["12"]["inputs"]["text"], sent["2"]["inputs"]["text"]) == ("a storm", "waves on a beach")


def test_a_typed_prompt_with_choices_is_resolved_for_each_job_by_its_seed(env):
    """{red|blue} in New task's prompt: each job picks, as ComfyUI's page does; the same seed makes the same pick, so a
    job made already is still known as made."""
    _root, _fc, client = env
    c = db.connect()
    from tests import samples
    root, _fc2, _ = env
    plain = {"1": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": "juggernautXL_ragnarok.safetensors"}},
             "2": {"class_type": "CLIPTextEncode", "inputs": {"text": "a quiet cafe", "clip": ["1", 1]}},
             "3": {"class_type": "CLIPTextEncode", "inputs": {"text": "", "clip": ["1", 1]}},
             "4": {"class_type": "EmptyLatentImage", "inputs": {"width": 1024, "height": 1024, "batch_size": 1}},
             "5": {"class_type": "KSampler", "inputs": {"model": ["1", 0], "positive": ["2", 0], "negative": ["3", 0], "latent_image": ["4", 0], "seed": 4242,
                                                       "steps": 8, "cfg": 1.0, "sampler_name": "euler", "scheduler": "simple", "denoise": 1.0}},
             "6": {"class_type": "VAEDecode", "inputs": {"samples": ["5", 0], "vae": ["1", 2]}},
             "7": {"class_type": "SaveImage", "inputs": {"images": ["6", 0], "filename_prefix": "ComfyUI"}}}
    samples.write_png(root / "choices.png", plain)
    scanner.scan([root], [], log=lambda *_: None)
    row = c.execute("SELECT * FROM images WHERE path LIKE '%choices.png'").fetchone()

    def texts(p):
        return [next(n["inputs"]["text"] for n in j["graph"].values() if n.get("class_type") == "CLIPTextEncode" and "cafe" in str(n["inputs"].get("text")))
                for j in p["send"]]
    req = {"seed_mode": "list", "seed_spec": "1-8", "prompt": {"positive": "a {red|blue|green} cafe", "negative": ""}}
    _p = generate.plan(c, row, req, client)
    print("DBG", {k: (n["class_type"], {i: v for i, v in n["inputs"].items() if isinstance(v, str)}) for k, n in _p["send"][0]["graph"].items()})
    first = texts(_p)
    assert len(first) == 8 and not any("{" in t for t in first) and len(set(first)) > 1, first
    assert texts(generate.plan(c, row, req, client)) == first  # the same jobs, the same picks
    # two pictures, each with its own prompt, the same seeds: each job picks on its own, not every seed 1 alike
    for name, words in (("choices-a.png", "a {red|blue|green|gold|white|black} cafe"), ("choices-b.png", "a {red|blue|green|gold|white|black} cafe at night")):
        g = json.loads(json.dumps(plain))
        g["2"]["inputs"]["text"] = words
        samples.write_png(root / name, g)
    scanner.scan([root], [], log=lambda *_: None)
    rows = [c.execute("SELECT * FROM images WHERE path LIKE ?", (f"%{n}",)).fetchone() for n in ("choices-a.png", "choices-b.png")]
    colour = lambda t: t.split()[1]  # noqa: E731
    picks = [[colour(t) for t in texts(generate.plan(c, r, {"seed_mode": "list", "seed_spec": "1-8"}, client))] for r in rows]
    assert all(len(p) == 8 for p in picks) and picks[0] != picks[1], picks


def test_a_text_encoder_and_a_vae_are_settings_of_a_workflow_that_loads_them():
    """Flux loads two text encoders and a VAE: each is a setting, written into the loader, every loader of the same
    file included (a second pass's). A checkpoint carries its own: no such settings."""
    from app.anatomy import Anatomy
    g = {"1": {"class_type": "UNETLoader", "inputs": {"unet_name": "flux1-dev.safetensors", "weight_dtype": "default"}},
         "2": {"class_type": "DualCLIPLoader", "inputs": {"clip_name1": "clip_l.safetensors", "clip_name2": "t5xxl_fp16.safetensors", "type": "flux"}},
         "3": {"class_type": "VAELoader", "inputs": {"vae_name": "ae.safetensors"}},
         "4": {"class_type": "CLIPTextEncode", "inputs": {"text": "a cat", "clip": ["2", 0]}},
         "5": {"class_type": "EmptySD3LatentImage", "inputs": {"width": 1024, "height": 1024, "batch_size": 1}},
         "6": {"class_type": "KSampler", "inputs": {"seed": 1, "steps": 20, "cfg": 1.0, "sampler_name": "euler", "scheduler": "simple", "denoise": 1.0,
                                                    "model": ["1", 0], "positive": ["4", 0], "negative": ["4", 0], "latent_image": ["5", 0]}},
         "7": {"class_type": "VAEDecode", "inputs": {"samples": ["6", 0], "vae": ["3", 0]}},
         "8": {"class_type": "VAELoader", "inputs": {"vae_name": "ae.safetensors"}}}
    a = Anatomy(g)
    labels = {x["key"]: x["label"] for x in generate._settings(a) if x["key"] in a.files}
    assert labels == {"text_encoder": "Text encoder", "text_encoder_2": "Text encoder 2", "vae": "VAE"}
    out = workflow.build(g, settings={"text_encoder_2": "t5xxl_fp8_e4m3fn.safetensors", "vae": "flux_vae.safetensors"})
    assert out["2"]["inputs"]["clip_name2"] == "t5xxl_fp8_e4m3fn.safetensors" and out["2"]["inputs"]["clip_name1"] == "clip_l.safetensors"
    assert out["3"]["inputs"]["vae_name"] == out["8"]["inputs"]["vae_name"] == "flux_vae.safetensors"
    assert not Anatomy(graph()).files



def test_a_job_made_again_takes_the_library_files_it_loads(env, tmp_path):
    """New task from an extended video: its job loads the video before the extension (now an artifact) from the
    engine's input folder, by its hash. The file goes to the engine with the job, wherever it runs."""
    from app import generate, users
    c = db.connect()
    before = tmp_path / ".artifacts" / "before.mp4"
    before.parent.mkdir()
    before.write_bytes(b"video")
    c.execute("INSERT INTO artifacts (job, kind, label, path, sha256, profile) VALUES ('j1', 'extended', 'Before', ?, ?, ?)",
              (str(before), "ab" * 32, users.ROOT_PROFILE))
    pic = c.execute("SELECT path, sha256 FROM images WHERE missing = 0 LIMIT 1").fetchone()
    graph = {"1": {"class_type": "LoadVideo", "inputs": {"file": f"shelf-{'ab' * 8}.mp4"}},
             "2": {"class_type": "LoadImage", "inputs": {"image": f"shelf-{pic['sha256'][:16]}.png"}},
             "3": {"class_type": "LoadImage", "inputs": {"image": f"shelf-{'cd' * 8}.png"}}}  # gone from the library: the engine's own, if it has it
    assert sorted(generate.library_inputs(c, graph)) == sorted([(str(before), f"shelf-{'ab' * 8}.mp4"), (pic["path"], f"shelf-{pic['sha256'][:16]}.png")])


def test_new_task_from_an_enhanced_image_starts_from_its_generation_and_enhances_only_when_asked(env):
    """New task opened from an enhanced image made it again with the enhancement, unasked: 832×1216 typed, 4992×7296
    made. It starts from the image's generation now, and Then enhance runs the steps chosen, in the same job."""
    from app import enhance
    root, fc, client = env
    c = db.connect()
    row = _template()
    src = json.loads(row["graph_json"])
    whole = enhance.after_generation(src, ["face"], (row["width"], row["height"]), client)
    assert any(n["class_type"] == "FaceDetailer" for n in whole.values())
    c.execute("UPDATE images SET graph_json = ?, job = 'enh-1' WHERE id = ?", (json.dumps(whole), row["id"]))  # the enhanced image
    c.execute("INSERT INTO artifacts (job, kind, label, path, graph_json) VALUES ('enh-1', 'original', 'Before face', '/x.png', ?)", (json.dumps(src),))
    c.commit()
    row = c.execute("SELECT * FROM images WHERE id = ?", (row["id"],)).fetchone()
    ch = generate.choose(c, row, client, None)
    assert ch.name == generate.OWN and not any(n["class_type"] == "FaceDetailer" for n in ch.graph.values())  # its generation
    info = generate.template_info(c, row, client)
    assert info["can_enhance"] and "face" in info["enhance_needs"]
    plain = generate.work_out(c, {"image_id": row["id"], "workflow": "own", "seed_mode": "list", "seed_spec": "5"}, lambda: row, client, None)
    asked = generate.work_out(c, {"image_id": row["id"], "workflow": "own", "seed_mode": "list", "seed_spec": "5", "enhance": ["face"]}, lambda: row, client, None)
    job = lambda w: w["plans"][0][1]["send"][0]["graph"]  # noqa: E731
    assert not any(n["class_type"] == "FaceDetailer" for n in job(plain).values())
    assert any(n["class_type"] == "FaceDetailer" for n in job(asked).values())
    assert generate.task_of(job(asked), ["face", "textures"]) == "Text to image · then Face and Textures"


def test_a_new_video_starts_at_the_size_its_workflow_is_made_for_not_at_its_family_s_picture_size(monkeypatch):
    """MiniMax H3 makes pictures (2048 × 2048) and videos (864 × 480). A new text-to-video task started at 2048 × 2048:
    the family's picture size, some twenty times the video's."""
    from types import SimpleNamespace as NS

    from app import families, generate
    monkeypatch.setattr(families, "native_area", lambda f: 2048 * 2048)
    monkeypatch.setattr(families, "FAMILIES", {"minimax_h3": 1, "sdxl": 1})
    video = NS(latent_size=lambda: (864, 480), free={"seconds"}, length=None)
    picture = lambda size: NS(latent_size=lambda: size, free=set(), length=None)  # noqa: E731
    nothing, none = NS(latent_size=lambda: None, free=set(), length=None), {"id": None, "width": None, "height": None}
    h3 = lambda own=False: NS(family="minimax_h3", own=own)  # noqa: E731
    assert generate._size(video, nothing, h3(), none) == (864, 480)                              # a new task
    square = NS(latent_size=lambda: (2048, 2048), free=set(), length=None, family="minimax_h3")
    assert generate._size(video, square, h3(), none) == (640, 640)                               # a picture of its family, made a video
    wide = NS(latent_size=lambda: (1536, 1024), free=set(), length=None, family="sdxl")
    w, h = generate._size(video, wide, h3(), none)                                               # a picture of another family: its aspect
    assert abs(w * h - 864 * 480) < 864 * 480 * 0.06 and abs(w / h - 1.5) < 0.06
    same = NS(latent_size=lambda: (1536, 1024), free=set(), length=None, family="minimax_h3")
    assert generate._size(picture((2048, 2048)), same, h3(), none) == (1536, 1024)               # a picture, its family: as it was
    was = NS(latent_size=lambda: (960, 544), free={"seconds"}, length=None, family="minimax_h3")
    assert generate._size(video, was, h3(), none) == (960, 544)                                  # a video made again: the size it was given
    assert generate._size(picture((2048, 2048)), nothing, h3(), none) == (2048, 2048)            # a new picture: the picture's
