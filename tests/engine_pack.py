"""A file of the engine's pack (engine/comfyshelf_live), loaded as the engine would, without the pack's own start
(which needs ComfyUI): its files import each other."""
import importlib
import sys
import types
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent / "engine" / "comfyshelf_live"


def load(monkeypatch, name: str):
    pack = types.ModuleType("comfyshelf_live_t")
    pack.__path__ = [str(HERE)]
    monkeypatch.setitem(sys.modules, "comfyshelf_live_t", pack)
    for old in [k for k in sys.modules if k.startswith("comfyshelf_live_t.")]:
        monkeypatch.delitem(sys.modules, old)
    return importlib.import_module(f"comfyshelf_live_t.{name}")
