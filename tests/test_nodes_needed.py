"""A workflow's nodes the engine lacks, offered as what adds them with one click (app/nodes_needed.py): the engine's
update for ComfyShelf's own nodes, the pack that has any other node."""
import json
from pathlib import Path

from app import manager, nodes_needed
from app.routes import applying
from tests.test_templates import DEFS

ROOT = Path(__file__).resolve().parent.parent / "templates"


def test_an_engine_built_before_comfyshelfs_new_nodes_is_offered_its_update(monkeypatch):
    wf = json.loads((ROOT / "Video" / "wan22_redraw_video.json").read_text())
    old = lambda t: None if t.startswith("ShelfVideo") else DEFS(t)  # noqa: E731 - an engine from before Fit and Crop
    assert nodes_needed.unknown(wf, old) == ["ShelfVideoCrop", "ShelfVideoFit"]
    assert nodes_needed.unknown(wf, DEFS) == []
    assert nodes_needed.needs(["ShelfVideoCrop", "ShelfVideoFit"]) == [
        {"name": "ComfyShelf's engine nodes: ShelfVideoCrop, ShelfVideoFit", "url": "", "where": "engine"}]


def test_other_nodes_are_offered_by_the_pack_that_has_them(monkeypatch):
    monkeypatch.setattr(manager, "packs_for", lambda types: {
        "VHS_LoadVideo": [{"url": "https://github.com/x/vhs", "title": "Video Helper Suite", "stars": 9}],
        "VHS_VideoCombine": [{"url": "https://github.com/x/vhs", "title": "Video Helper Suite", "stars": 9}], "Nowhere": []})
    assert nodes_needed.needs(["VHS_LoadVideo", "VHS_VideoCombine", "Nowhere"]) == [
        {"name": "Nowhere (no known pack has this node)", "url": "", "where": "custom_nodes"},
        {"name": "Video Helper Suite", "url": "https://github.com/x/vhs", "where": "custom_nodes"}]  # one pack, once


def test_the_template_window_lists_the_nodes_it_lacks(monkeypatch):
    wf = json.loads((ROOT / "Video" / "wan22_redraw_video.json").read_text())
    old = lambda t: None if t.startswith("ShelfVideo") else DEFS(t)  # noqa: E731
    assert nodes_needed.needs(nodes_needed.unknown(wf, old))[0]["where"] == "engine"
    assert applying._missing(wf, old) == []  # the model files can't be read past an unknown node: the nodes say it
