"""3D models in the gallery (server/): a GLB file is read, drawn for its card, and made from a picture by a template."""
from __future__ import annotations

import io
import json

import pytest

import importlib.util
from pathlib import Path

_spec = importlib.util.spec_from_file_location("models3d_test_glbs", Path(__file__).with_name("glbs.py"))
_glbs = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_glbs)
box = _glbs.box


@pytest.fixture
def glb():
    import app.web  # noqa: F401 - the app, with its extensions
    from app import extensions
    return next(e for e in extensions.every() if e.id == "models3d").code.glb


def test_a_glb_says_what_it_carries_and_what_it_is_made_of(tmp_path, glb):
    p = tmp_path / "a.glb"
    p.write_bytes(box({"prompt": "{}", "workflow": json.dumps({"nodes": []}), "odd": 3}))
    assert glb.carried(p) == {"prompt": "{}", "workflow": '{"nodes": []}'}  # as ComfyUI wrote them: texts, by name
    assert glb.facts(p) == {"points": 8, "triangles": 12, "textures": 64, "colours": False}
    p.write_bytes(box(textured=False))
    assert glb.carried(p) == {} and glb.facts(p) == {"points": 8, "triangles": 12, "textures": None, "colours": True}
    for bad in (b"", b"not a model at all, just some text", box()[:40]):
        p.write_bytes(bad)
        with pytest.raises(OSError):
            glb.facts(p)


def test_its_picture_shows_the_model_with_its_own_colours(tmp_path, glb):
    import numpy as np
    p = tmp_path / "a.glb"
    p.write_bytes(box())
    im = glb.drawn(p, side=256, samples=200_000)
    a = np.asarray(im).astype(int)
    back = np.array(glb.BACK)
    model = (np.abs(a - back).sum(axis=2) > 40)
    assert im.size == (256, 256) and 0.2 < model.mean() < 0.7  # the box, with room around it
    assert (np.abs(a[0, 0] - back).sum() == 0) and model[128, 128]
    yellow, blue = (a[..., 0] > a[..., 2] + 40) & model, (a[..., 2] > a[..., 0] + 40) & model
    assert yellow.mean() > 0.05 and blue.mean() > 0.05  # its texture, both colours of it
    again = glb.drawn(p, side=256, samples=200_000)
    assert np.array_equal(np.asarray(again), np.asarray(im))  # the same picture every time: a thumbnail made twice is one
    p.write_bytes(box(textured=False))
    b = np.asarray(glb.drawn(p, side=256, samples=200_000)).astype(int)
    assert len({tuple(x) for x in b[(np.abs(b - back).sum(axis=2) > 40)][::50]}) > 20  # a colour at each point: many shades


def test_a_model_packed_for_3d_programs_only_says_it_cannot_be_drawn(tmp_path, glb):
    import struct
    raw = box()
    size = struct.unpack("<I", raw[12:16])[0]
    d = json.loads(raw[20:20 + size])
    d["extensionsRequired"] = ["KHR_draco_mesh_compression"]
    text = json.dumps(d).encode()
    text += b" " * (-len(text) % 4)
    rest = raw[20 + size:]
    p = tmp_path / "a.glb"
    p.write_bytes(struct.pack("<4sII", b"glTF", 2, 20 + len(text) + len(rest)) + struct.pack("<II", len(text), 0x4E4F534A) + text + rest)
    assert glb.facts(p)["triangles"] == 12
    with pytest.raises(OSError, match="cannot draw"):
        glb.drawn(p)


@pytest.fixture
def app(monkeypatch, tmp_path):
    from fastapi.testclient import TestClient

    import app.web as web
    from app import context, db, prefs
    from tests import test_web as T
    from tests.samples import make_demo
    shared = context.settings.db_path
    make_demo(tmp_path / "images")
    (tmp_path / "images" / "chair.glb").write_bytes(box({"prompt": "{}"}))
    monkeypatch.setattr(context.settings, "scan_dirs", [tmp_path / "images"])
    monkeypatch.setattr(context.settings, "data_dir", tmp_path)
    db._local.__dict__.clear()
    db.init(context.settings.db_path)
    prefs.forget()
    prefs.put("library.scan.min_age", 0)
    with TestClient(web.app) as c:
        c.post("/api/jobs/scan")
        T._wait(c)
        yield c
    db._local.__dict__.clear()
    db.init(shared)
    prefs.forget()


def test_the_gallery_keeps_3d_models_beside_pictures_and_videos(app):
    from PIL import Image
    got = app.get("/api/images", params={"kind": "3d"}).json()["items"]
    assert [i["path"].rsplit("/", 1)[-1] for i in got] == ["chair.glb"]
    one = got[0]
    assert not any(i["path"].endswith(".glb") for i in app.get("/api/images", params={"kind": "images", "limit": 500}).json()["items"])
    thumb = app.get(one["thumb"])
    assert thumb.status_code == 200
    im = Image.open(io.BytesIO(thumb.content)).convert("RGB")
    assert len(set(im.resize((16, 16)).getdata())) > 4  # a picture of the model, not a plain card
    assert app.get(one["file"]).content[:4] == b"glTF"  # the file itself: what the viewer loads
    assert app.get(f"/api/x/models3d/models/{one['id']}").json() == {"points": 8, "triangles": 12, "textures": 64, "colours": False}
    picture = app.get("/api/images", params={"kind": "images", "limit": 1}).json()["items"][0]
    assert app.get(f"/api/x/models3d/models/{picture['id']}").status_code == 404
    added = app.post("/api/images/add", params={"name": "table.glb"}, content=box(textured=False))  # from a device
    assert added.status_code == 200, added.text


def test_a_3d_model_is_made_from_a_picture_by_a_template_of_its_own():
    import app.web  # noqa: F401 - the app, with its extensions
    from app import converting, kinds, templates
    assert converting.KINDS["i2m"] == "Image to 3D model" and kinds.get("3d").owner == "models3d"
    found = {t["path"]: t for t in converting.of_kind("i2m")}
    assert set(found) == {"local:shelf/3D/image_to_3d_model.json", "local:shelf/3D/image_to_3d_model_trellis2.json"}, found
    assert {t["family"] for t in found.values()} == {"trellis"} and next(iter(found.values()))["model"] == "pixal3d_int8_convrot.safetensors"
    wf = json.loads(templates.file("local:shelf/3D/image_to_3d_model.json").read_text())
    assert converting.kind_of(wf) == "i2m" and converting.usable(wf)
    assert not [t for t in converting.of_kind("i2i") if "3D/" in t["path"]]  # not offered where a picture is changed into a picture


from tests.test_generate import env  # noqa: E402, F401 - the fixture: a library and an engine that answers


def test_new_task_opens_for_a_picture_to_become_a_3d_model_and_queues_it(env, monkeypatch, tmp_path):  # noqa: F811
    import app.web  # noqa: F401
    from app import db, generate, scanner
    from tests.samples import write_png
    root, fc, client = env
    files = {"pixal3d_int8_convrot.safetensors": ("UNETLoader", "unet_name", "diffusion")}
    have = generate.shelf_mod.model_files
    monkeypatch.setattr(generate.shelf_mod, "model_files", lambda c: {**have(c), **files})
    monkeypatch.setattr(generate.shelf_mod, "models", lambda c, cl: {"trellis": list(files)})
    monkeypatch.setattr(generate.shelf_mod, "missing", lambda client, graph: [])
    monkeypatch.setattr(generate.graph_mod, "check", lambda graph, node: [])
    c = db.connect()
    p = write_png(tmp_path / "scan" / "chair.png", None)
    scanner.scan([tmp_path / "scan"], [], log=lambda *_: None)
    row = generate.template_row(c, c.execute("SELECT id FROM images WHERE path = ?", (str(p),)).fetchone()[0], any_file=True)
    info = generate.template_info(c, row, client, workflow="kind:i2m")
    assert info["kind"] == "i2m" and info["kind_label"] == "Image to 3D model" and not info["problem"], info["problem"]
    assert info["workflow"] == "template:local:shelf/3D/image_to_3d_model.json" and info["family"] == "trellis"
    assert [w["label"] for w in info["workflows"]] and {g["family"] for g in info["models"]} == {"trellis"}
    assert not info["prompt"]["editable"] and info["prompt"]["wordless"] and info["seedable"]  # no words: the picture says it all
    plan = generate.plan(c, row, {"model": info["model"], "workflow": info["workflow"], "seed_mode": "list", "seed_spec": "7"}, client)
    graph = plan["send"][0]["graph"]
    from app import converting, media
    assert converting.kind_of(graph) == "i2m" and media.kind_of_graph(graph) == "3d"
    saved = [n for n in graph.values() if n["class_type"] == "SaveGLB"]
    loaded = [n for n in graph.values() if n["class_type"] == "LoadImage"]
    assert len(saved) == 1 and len(loaded) == 1 and loaded[0]["inputs"]["image"] != "example.png"  # the picture given, not the template's
    assert {n["inputs"]["seed"] for n in graph.values() if n["class_type"] == "KSampler"} == {7}


def test_a_model_made_here_is_described_by_its_job_though_no_words_made_it():
    """Its prompt is a picture: the model, seed and settings are read all the same, and models of one picture are a group."""
    import gzip
    import random

    import app.web  # noqa: F401
    from app import canvas, comfymeta, templates
    defs = json.loads(gzip.decompress((Path(__file__).parents[3] / "tests" / "fixtures" / "engine_object_info.json.gz").read_bytes())).get
    job = canvas.to_api(json.loads(templates.file("local:shelf/3D/image_to_3d_model.json").read_text()), defs, random.Random(0))
    meta = comfymeta.parse_graph(job)
    assert (meta["model"], meta["family"], meta["positive"], meta["sampler"]) == ("pixal3d_int8_convrot", "trellis", "", "euler")
    again = {k: ({**n, "inputs": {**n["inputs"], "seed": 9}} if n["class_type"] == "KSampler" else n) for k, n in job.items()}
    other = {k: ({**n, "inputs": {**n["inputs"], "image": "another.png"}} if n["class_type"] == "LoadImage" else n) for k, n in job.items()}
    assert comfymeta.parse_graph(again)["prompt_hash"] == meta["prompt_hash"] != comfymeta.parse_graph(other)["prompt_hash"]
