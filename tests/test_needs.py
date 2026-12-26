"""What something needs to work, in one language (app/needs), and what of it is missing."""
import json
from pathlib import Path

import pytest

from app import needs

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def here(monkeypatch):
    """The model files there are, in the models folders and in the archive; and the engine's nodes."""
    from app import archive, comfy, context
    files = {"text_encoders/qwen_3_4b.safetensors": {}, "loras/speed/fast.safetensors": {}}
    monkeypatch.setattr(archive, "on_disk", lambda: files)
    monkeypatch.setattr(archive, "archived", lambda c: {"vae/old.safetensors": {}})

    class Engine(comfy.Client):
        def object_info(self, cache_s=60):
            return {"KSampler": {}}
    monkeypatch.setattr(context, "comfy_client", Engine("http://127.0.0.1:9"))
    return files


def model(file, folder="text_encoders"):
    return {"model": file, "folder": folder, "url": f"https://example.com/{file}"}


def test_a_model_is_met_by_its_file_wherever_it_is_and_whatever_its_precision(here):
    assert needs.missing(model("qwen_3_4b.safetensors")) == []
    assert needs.missing(model("fast.safetensors", "loras")) == []           # in a folder of its own
    assert needs.missing(model("old.safetensors", "vae")) == []              # in the archive
    here["text_encoders/qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors"] = {}
    assert needs.missing(model("qwen3vl_32b_minimax_h3_int8_convrot.safetensors")) == []        # another precision of it
    assert needs.missing(model("fast.safetensors")) == [{"name": "fast.safetensors", "url": "https://example.com/fast.safetensors", "where": "models/text_encoders"}]


def test_any_asks_for_the_one_that_lacks_least_and_all_for_each_thing_once(here):
    a, b, c = model("a.safetensors"), model("b.safetensors"), model("c.safetensors")
    names = lambda need: [m["name"] for m in needs.missing(need)]  # noqa: E731
    assert names({"any": [a, model("qwen_3_4b.safetensors")]}) == []
    assert names({"any": [a, b]}) == ["a.safetensors"]
    assert names({"any": [{"all": [a, b]}, c]}) == ["c.safetensors"]
    assert names({"all": [a, {"all": [a, b]}]}) == ["a.safetensors", "b.safetensors"]
    assert names({"nodes": ["KSampler"]}) == [] and names({"nodes": ["ShelfThing"]}) == ["ComfyShelf's engine nodes: ShelfThing"]


def test_one_not_written_as_a_need_says_so():
    for wrong in ({}, {"modle": "x"}, {"model": "x", "any": []}, "x"):
        with pytest.raises(needs.Wrong):
            needs.missing(wrong)


def test_the_page_asks_by_name_or_as_written(here):
    from fastapi.testclient import TestClient

    import app.web as web
    from app import context, db, prefs
    db._local.__dict__.clear()
    db.init(context.settings.db_path)
    prefs.forget()
    with TestClient(web.app) as c:
        assert c.post("/api/needs", json={"of": ["movies:writing"]}).json() == {"missing": [], "unknown": None}
        del here["text_encoders/qwen_3_4b.safetensors"]
        got = c.post("/api/needs", json={"of": ["movies:writing", model("a.safetensors")]}).json()["missing"]
        assert [m["name"] for m in got] == ["qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors", "a.safetensors"]
        assert c.post("/api/needs", json={"of": ["movies:nothing"]}).status_code == 422
        movies = next(e for e in c.get("/api/extensions").json() if e["id"] == "movies")
        assert {n["name"]: n["optional"] for n in movies["needs"]} == {"movies:scenes": False, "movies:writing": True, "movies:cutting": True}


@pytest.mark.parametrize("d", sorted((ROOT / "extensions").iterdir()), ids=lambda d: d.name)
def test_what_ours_need_is_written_right(d):
    """Each need says what it is for; each template it names is there, and each model's link leads to that file."""
    from app import templates
    if not (d / "manifest.json").is_file():
        return

    def look(need):
        assert len([k for k in needs.KINDS if k in need]) == 1, need
        for x in need.get("any", need.get("all", [])):
            look(x)
        if "template" in need:
            assert templates.file(need["template"]).is_file()
        if "model" in need:
            assert need["url"].startswith("https://") and need["url"].endswith("/" + need["model"]) and need["folder"]
    for need in json.loads((d / "manifest.json").read_text()).get("needs", {}).values():
        assert need["for"]
        look(need)
