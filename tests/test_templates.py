"""ComfyShelf's shipped templates (templates/): each one opens and runs on the pinned engine as it is, every model it
names can be downloaded, and each says what it is for. Read against the engine's node definitions
(tests/fixtures/engine_object_info.json.gz)."""
import gzip
import json
from pathlib import Path

import pytest

from app import canvas, graph
from tools import templates as builder

ROOT = Path(__file__).resolve().parent.parent
DEFS = json.loads(gzip.decompress((Path(__file__).parent / "fixtures" / "engine_object_info.json.gz").read_bytes())).get
FILES = sorted([*(ROOT / "templates").rglob("*.json"), *(ROOT / "extensions").glob("*/templates/**/*.json")])  # ours, and our extensions'
MODEL = (".safetensors", ".ckpt", ".pt", ".pth", ".bin", ".gguf", ".sft")


def _named_models(wf: dict) -> tuple[set[str], set[str]]:
    """(the model files its nodes name, those given a download link)."""
    named, linked = set(), set()
    for n in [*wf["nodes"], *(m for sub in (wf.get("definitions") or {}).get("subgraphs") or [] for m in sub["nodes"])]:
        named |= {v.split("/")[-1] for v in n.get("widgets_values") or [] if isinstance(v, str) and v.endswith(MODEL)}
        linked |= {m["name"] for m in (n.get("properties") or {}).get("models") or [] if m.get("url", "").startswith("https://")}
    return named, linked


@pytest.mark.parametrize("path", FILES, ids=lambda p: f"{p.parent.name}/{p.stem}")
def test_a_template_runs_on_the_engine_as_it_is(path):
    wf = json.loads(path.read_text())
    api = canvas.to_api(wf, DEFS)
    named, linked = _named_models(wf)
    wrong = [m for m in graph.check(api, DEFS) if not any(f in m for f in named)]  # a model not downloaded yet is fine
    assert not wrong, wrong
    assert named <= linked, f"no download link for {sorted(named - linked)}"


@pytest.mark.parametrize("path", FILES, ids=lambda p: f"{p.parent.name}/{p.stem}")
def test_only_a_seed_is_another_each_time(path):
    """A width or a length marked "randomize" would be given the seed's number."""
    from app.routes import applying
    wf = json.loads(path.read_text())
    if found := applying._box(wf):
        assert [s["name"] for s in applying._settings(wf, DEFS) if applying._randomized(found[1], s["name"], DEFS) and "seed" not in s["name"].lower()] == []
    for g in [wf, *((wf.get("definitions") or {}).get("subgraphs") or [])]:
        assert [n.get("title") for n in g["nodes"] if n["type"] == "PrimitiveInt" and "randomize" in n["widgets_values"][1:] and "seed" not in (n.get("title") or "").lower()] == []


@pytest.mark.parametrize("path", FILES, ids=lambda p: f"{p.parent.name}/{p.stem}")
def test_a_template_says_what_it_is_for(path):
    shelf = json.loads(path.read_text())["extra"]["shelf"]
    assert shelf.get("title") and shelf.get("description") and shelf.get("tags")


@pytest.mark.parametrize("name", builder.names())
def test_a_built_template_is_its_spec_as_it_stands(name):
    """templates/ holds what tools/templates.py builds from tools/template_specs/: rebuilt, nothing changes."""
    path, wf = builder.build(name, DEFS)
    assert path.is_file(), f"{path} is not built: python -m tools.templates {name}"
    assert json.loads(path.read_text()) == json.loads(json.dumps(wf)), f"{path} is out of date: python -m tools.templates {name}"
    assert {"purpose", "vram"} <= set(wf["extra"]["shelf"])


def _plain_ids(api: dict) -> dict:
    """A job with its node ids as they are before packing (a node inside a subgraph is "instance:node"), without the
    name of the box each node came from (what the Queue calls the job)."""
    last = lambda v: v.rsplit(":", 1)[-1]  # noqa: E731
    return {last(k): {**n, "_meta": {m: x for m, x in n["_meta"].items() if m not in ("in", "set")}, "inputs": {i: [last(v[0]), v[1]] if isinstance(v, list) and len(v) == 2 and isinstance(v[0], str) else v
                                      for i, v in n["inputs"].items()}} for k, n in api.items()}


@pytest.mark.parametrize("name", builder.names())
def test_a_packed_template_makes_the_same_job_as_its_nodes_unpacked(name, monkeypatch):
    """Packing a template into a subgraph changes what the canvas shows, never what runs."""
    import random
    _, packed = builder.build(name, DEFS)
    monkeypatch.setattr(builder, "PLAIN", {name.split("/")[0].capitalize(), name.rpartition(":")[2].split("/")[0]})
    _, plain = builder.build(name, DEFS)
    assert _plain_ids(canvas.to_api(packed, DEFS, random.Random(0))) == canvas.to_api(plain, DEFS, random.Random(0))


def test_every_setting_of_a_template_window_says_what_it_does():
    """A template a menu opens (Enhance on a video) shows its box's settings in a window: each has a tip (SPEC tips),
    shown on its name, as every setting in Settings has. The seed is New task's seed choice, not a field."""
    import json
    media = {"IMAGE", "VIDEO", "AUDIO", "MASK", "LATENT"}
    without, windows = [], 0
    for f in sorted((ROOT / "templates").glob("*/*.json")):
        wf = json.loads(f.read_text())
        shelf = (wf.get("extra") or {}).get("shelf") or {}
        if not shelf.get("applies_to"):
            continue
        windows += 1
        for sub in (wf.get("definitions") or {}).get("subgraphs") or []:
            for i in sub.get("inputs", []):
                if i.get("type") not in media and i["name"] != "seed" and not (shelf.get("tips") or {}).get(i["name"]):
                    without.append(f"{f.name}: {i['name']}")
    assert windows >= 10 and without == []
