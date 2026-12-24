"""Counts' detectors run on the engine's own card (engine/comfyshelf_inspect: _predict), and on the processor only
when the card refuses them. Loaded with stand-ins for PyTorch and ComfyUI, which this machine does not have."""
from __future__ import annotations

import importlib.util
import sys
import types
from pathlib import Path

import pytest


@pytest.fixture
def node(monkeypatch):
    dev = types.SimpleNamespace(type="xpu", index=None)
    mm = types.ModuleType("comfy.model_management")
    mm.get_torch_device = lambda: dev
    comfy = types.ModuleType("comfy")
    comfy.model_management, comfy.utils = mm, types.ModuleType("comfy.utils")
    for name, mod in (("torch", types.ModuleType("torch")), ("comfy", comfy), ("comfy.model_management", mm),
                      ("comfy.utils", comfy.utils), ("folder_paths", types.ModuleType("folder_paths"))):
        monkeypatch.setitem(sys.modules, name, mod)
    path = Path(__file__).resolve().parent.parent / "engine" / "comfyshelf_inspect" / "__init__.py"
    # loaded as the package it is (its own files beside it: failing.py), as ComfyUI loads a node pack
    spec = importlib.util.spec_from_file_location("inspect_nodes", path, submodule_search_locations=[str(path.parent)])
    m = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, "inspect_nodes", m)
    spec.loader.exec_module(m)
    return m, dev


class Detector:
    def __init__(self, refuses=()):
        self.refuses, self.on = set(refuses), []

    def predict(self, img, conf, device, verbose):
        self.on.append(device)
        if device in self.refuses:
            raise RuntimeError(f"{device} not supported")
        return ["found"]


def test_counts_runs_on_the_engines_card(node):
    m, _dev = node
    d = Detector()
    assert m._predict(d, "img", 0.4) == "found" and d.on == ["xpu:0"]


def test_a_card_that_refuses_counts_leaves_it_on_the_processor_from_then_on(node, capsys):
    m, _dev = node
    d = Detector(refuses={"xpu:0"})
    assert m._predict(d, "img", 0.4) == "found" and d.on == ["xpu:0", "cpu"]
    assert m._predict(d, "img", 0.4) == "found" and d.on == ["xpu:0", "cpu", "cpu"]  # not tried on the card again
    assert "runs on the processor" in capsys.readouterr().out


def test_an_engine_without_a_card_runs_counts_on_the_processor(node):
    m, dev = node
    dev.type = "cpu"
    d = Detector()
    m._predict(d, "img", 0.4)
    assert d.on == ["cpu"]
