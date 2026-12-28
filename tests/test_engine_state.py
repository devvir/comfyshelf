"""engine/comfyshelf_live/steps.py: a job's memory, step by step, as the engine follows it."""
import types

from tests import engine_pack


def followed(monkeypatch):
    steps = engine_pack.load(monkeypatch, "steps")
    sent, held, begun = [], [0], []
    monkeypatch.setattr(steps, "_watch", lambda read: None)  # no clock in a test: the memory is read at the engine's events
    server = types.SimpleNamespace(send_sync=lambda e, d, sid=None: sent.append(e))
    steps.follow(server, on_begin=lambda: begun.append(1), read=lambda: {"own": held[0]})
    return steps, server.send_sync, held, sent, begun


def test_the_node_that_held_the_most_memory_is_kept_for_the_job(monkeypatch):
    steps, send, held, sent, begun = followed(monkeypatch)
    send("execution_start", {})
    for node, during in (("4", 10), ("8", 50), ("9", 30)):  # each node's memory is read as the next one starts
        send("executing", {"node": node})
        held[0] = during
        send("progress", {"node": node})
    send("executing", {"node": None})
    assert steps.most() == {"node": "8", "ram": 50} and sent[0] == "execution_start" and begun == [1]
    send("execution_start", {})  # the next job counts from nothing
    assert steps.most() is None and steps.said() == {"node": None, "steps": []}


def test_a_job_s_steps_say_what_was_held_as_each_began_and_the_most_meanwhile(monkeypatch):
    """Where in a job the memory is taken: the queue keeps room for that step, not for the whole job."""
    steps, send, held, _, _ = followed(monkeypatch)
    send("execution_start", {})
    held[0] = 5
    send("executing", {"node": "1"})   # a loader: 5 held as it begins
    held[0] = 20
    send("executing", {"node": "2"})   # the loader ended holding 20: its most. The sampler begins with them
    held[0] = 22
    send("progress", {})
    held[0] = 21
    send("executing", {"node": "3"})   # the decode
    held[0] = 48
    send("progress", {})
    held[0] = 20
    got = steps.said()
    assert got["node"] == "3"
    assert [(s["node"], s["ram"], s["most"]) for s in got["steps"]] == [("1", 5, 20), ("2", 20, 22), ("3", 21, 48)]
    send("executing", {"node": None})  # the job ended: nothing runs, what was seen stays until the next job
    assert steps.said()["node"] is None and len(steps.said()["steps"]) == 3
