"""A running job's progress goes to the pages as it happens (job.progress), not asked for: the monitor says each step and
frame, and live.tell sends a few a second at most, the last of a burst always."""
import time

from app import live, monitor as monitor_mod
from app.monitor import Monitor


def test_the_monitor_says_each_step_and_frame_of_a_job(monkeypatch):
    told: list[str] = []
    monkeypatch.setattr(monitor_mod, "listener", lambda m, pid: told.append(pid))
    m = Monitor("http://127.0.0.1:1", "x")
    m._event({"type": "execution_start", "data": {"prompt_id": "p1"}})
    m._event({"type": "executing", "data": {"prompt_id": "p1", "node": "3"}})
    m._event({"type": "progress", "data": {"prompt_id": "p1", "node": "3", "value": 1, "max": 4}})
    m._binary((1).to_bytes(4, "big") + (1).to_bytes(4, "big") + b"jpeg")
    m._event({"type": "executing", "data": {"prompt_id": "p1", "node": None}})  # over: said by job.ended, not here
    assert told == ["p1", "p1", "p1"]
    assert m.snapshot()["task"] is None


def test_a_burst_of_steps_is_sent_once_now_and_once_at_its_end(monkeypatch):
    sent: list[int] = []
    monkeypatch.setattr(live, "EVERY_S", 0.2)
    monkeypatch.setattr(live, "_send", lambda m, pid: (live._sent.__setitem__(pid, time.time()), live._later.pop(pid, None), sent.append(1)))
    live._sent.clear()
    live._later.clear()
    for _ in range(10):  # ten steps at once
        live.tell(None, "p2")  # type: ignore[arg-type]
    assert len(sent) == 1  # the first at once
    time.sleep(0.35)
    assert len(sent) == 2  # the last of the burst, once the wait was over
