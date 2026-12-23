"""engine/comfyshelf_live/state.py: the node that ran when the engine's process held the most memory, per job."""
import importlib.util
import sys
import types
from pathlib import Path


def test_the_node_that_held_the_most_memory_is_kept_for_the_job(monkeypatch):
    monkeypatch.setitem(sys.modules, "torch", types.SimpleNamespace())
    spec = importlib.util.spec_from_file_location("st", Path(__file__).resolve().parent.parent / "engine" / "comfyshelf_live" / "state.py")
    st = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(st)
    sent, held = [], [0]
    monkeypatch.setattr(st, "_memory", lambda: {"own": held[0]})
    monkeypatch.setattr(st, "new_job", lambda: None)
    server = types.SimpleNamespace(routes=types.SimpleNamespace(get=lambda path: (lambda f: f)), send_sync=lambda e, d, sid=None: sent.append(e))
    st.serve(server)
    send = server.send_sync
    send("execution_start", {})
    for node, during in (("4", 10), ("8", 50), ("9", 30)):  # each node's memory is read as the next one starts
        send("executing", {"node": node})
        held[0] = during
        send("progress", {"node": node})
    send("executing", {"node": None})
    assert st._most == {"node": "8", "ram": 50} and sent[0] == "execution_start"
    send("execution_start", {})  # the next job counts from nothing
    assert st._most == {"node": None, "ram": 0}
