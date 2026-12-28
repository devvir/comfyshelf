"""The engine's pack installer (engine/install_nodes.sh): each pack at its commit, its repository kept in the cache
between builds and only fetched again for a commit it lacks."""
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GIT = ["git", "-c", "user.email=a@b", "-c", "user.name=a"]


def commit(repo: Path, name: str) -> str:
    (repo / name).write_text(name)
    subprocess.run([*GIT, "-C", str(repo), "add", name], check=True)
    subprocess.run([*GIT, "-C", str(repo), "commit", "-qm", name], check=True)
    return subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()


def install(tmp: Path, url: str, sha: str):
    (tmp / "list").write_text(f"# a pack\n{url} {sha}\n")
    into = tmp / "into"
    subprocess.run(["rm", "-rf", str(into)], check=True)
    into.mkdir()
    subprocess.run(["sh", str(ROOT / "engine/install_nodes.sh"), str(tmp / "list"), str(into), str(tmp / "cache")], check=True, capture_output=True)
    return into / "Pack"


def test_packs_at_their_commit_from_the_cache(tmp_path):
    repo = tmp_path / "Pack"
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    first = commit(repo, "one.py")
    (tmp_path / "cache").mkdir()
    pack = install(tmp_path, f"file://{repo}", first)
    assert (pack / "one.py").exists() and not (pack / ".git").exists()  # no requirements.txt: fine
    second = commit(repo, "two.py")
    assert (install(tmp_path, f"file://{repo}", second) / "two.py").exists()  # a newer commit: fetched into the cache
    assert not (install(tmp_path, f"file://{repo}", first) / "two.py").exists()  # an older one: from the cache


def test_the_engine_tells_comfyshelf_about_every_task(monkeypatch):
    """engine/comfyshelf_live: what ComfyUI sends only to the page that queued a task goes to ComfyShelf too."""
    import importlib.util
    import sys
    import types

    sent = []

    class PromptServer:
        instance = None

        def __init__(self):
            self.sockets = {"comfyshelf-1a2b": object(), "page-77": object()}

        def send_sync(self, event, data, sid=None):
            sent.append((event, data, sid))

    PromptServer.instance = PromptServer()
    monkeypatch.setitem(sys.modules, "server", types.SimpleNamespace(PromptServer=PromptServer))
    spec = importlib.util.spec_from_file_location("comfyshelf_live", ROOT / "engine/comfyshelf_live/__init__.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    assert m.NODE_CLASS_MAPPINGS == {}
    ps = PromptServer.instance
    ps.send_sync("progress", {"value": 3}, "page-77")          # the page's task: to ComfyShelf too
    ps.send_sync("status", {"q": 1}, None)                      # to everyone already
    ps.send_sync("executing", {"node": "5"}, "comfyshelf-1a2b")  # ComfyShelf's own
    assert sent == [("progress", {"value": 3}, "page-77"), ("progress", {"value": 3}, "comfyshelf-1a2b"),
                    ("status", {"q": 1}, None), ("executing", {"node": "5"}, "comfyshelf-1a2b")]


def test_the_engine_says_what_it_holds(monkeypatch):
    """engine/comfyshelf_live/state.py: the models loaded, the card's memory as its runtime reports it for the whole
    card, and a job's peak. A figure the runtime does not give is left out, not guessed."""
    import sys
    import types

    class Dev:
        type = "xpu"

    class Patcher:
        model = types.SimpleNamespace(model=type("SDXL", (), {})())

        def model_memory(self):
            return 5 * 2**30

        def model_loaded_memory(self):
            return 4 * 2**30

    class Broken:  # a release that names things otherwise
        pass

    resets = []
    xpu = types.SimpleNamespace(mem_get_info=lambda d: (20 * 2**30, 32 * 2**30), max_memory_allocated=lambda d: 9 * 2**30, memory_reserved=lambda d: 11 * 2**30,
                                reset_peak_memory_stats=lambda d: resets.append(d))
    mm = types.SimpleNamespace(current_loaded_models=[Patcher(), Broken()], get_torch_device=lambda: Dev(),
                               get_free_memory=lambda d: 27 * 2**30, get_total_memory=lambda d: 32 * 2**30)
    monkeypatch.setitem(sys.modules, "torch", types.SimpleNamespace(xpu=xpu))
    monkeypatch.setitem(sys.modules, "comfy", types.SimpleNamespace(model_management=mm))
    monkeypatch.setitem(sys.modules, "comfy.model_management", mm)
    from tests import engine_pack
    m = engine_pack.load(monkeypatch, "state")
    got = m.read()
    assert got["ram_most"] is None and got["node"] is None and got["steps"] == []  # no job yet
    got = {k: got[k] for k in ("card", "loaded")}
    assert got["card"] == {"kind": "xpu", "total": 32 * 2**30, "free": 20 * 2**30, "peak": 9 * 2**30, "own": 11 * 2**30, "card_wide": True}
    assert got["loaded"] == [{"name": "SDXL", "size": 5 * 2**30, "on_card": 4 * 2**30}, {"name": None, "size": None, "on_card": None}]
    m.new_job()
    assert len(resets) == 1
    # a runtime with no figure for the whole card: ComfyUI's own (its use only), and said so
    del xpu.mem_get_info
    card = m.read()["card"]
    assert card["free"] == 27 * 2**30 and card["card_wide"] is False
    # the CPU: no card
    Dev.type = "cpu"
    assert m.read()["card"] == {"kind": "cpu", "total": None, "free": None, "peak": None, "own": None, "card_wide": False}
