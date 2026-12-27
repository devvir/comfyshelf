"""engine/comfyshelf_gguf: ComfyUI-GGUF is given the names of the models ComfyUI reads and its list lacks."""
import importlib.util
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _teach():
    spec = importlib.util.spec_from_file_location("teach", ROOT / "engine" / "comfyshelf_gguf" / "teach.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m.teach


def _pack(have):
    return types.SimpleNamespace(IMG_ARCH_LIST=have, gguf_sd_loader=lambda *a: None)


def test_the_list_takes_the_names_once_and_only_comfyui_ggufs_list():
    teach, pack, other = _teach(), _pack({"flux", "wan"}), types.SimpleNamespace(IMG_ARCH_LIST={"x"})
    assert teach([other, pack, None]) == ["minimax_h3"]
    assert pack.IMG_ARCH_LIST == {"flux", "wan", "minimax_h3"} and other.IMG_ARCH_LIST == {"x"}
    assert teach([pack]) == []  # there already (taught, or ComfyUI-GGUF has it by now): nothing added
    listed = _pack(["flux"])
    assert teach([listed]) == ["minimax_h3"] and listed.IMG_ARCH_LIST == ["flux", "minimax_h3"]


def test_without_comfyui_gguf_there_is_nothing_to_teach():
    assert _teach()([types.SimpleNamespace(), None]) is None


def test_the_pack_is_built_into_the_engine_both_ways():
    assert "COPY comfyshelf_gguf /opt/comfyui/custom_nodes/comfyshelf_gguf" in (ROOT / "engine" / "Dockerfile").read_text()
    assert "engine/comfyshelf_gguf" in (ROOT / "engine" / "native.sh").read_text()
