"""The machine's load (app/machine.py): read from /proc, said to the pages while the setting is on."""
import builtins
import io

from app import machine

STAT = ["cpu  100 0 100 700 100 0 0 0 0 0\n", "cpu  400 0 200 900 100 0 0 0 0 0\n"]
MEM = "MemTotal:       64000000 kB\nMemFree:         1000000 kB\nMemAvailable:   16000000 kB\nSwapTotal:       8000000 kB\nSwapFree:        6000000 kB\n"


def _proc(monkeypatch, stat):
    real = builtins.open
    monkeypatch.setattr(builtins, "open", lambda p, *a, **k: io.StringIO(stat.pop(0) if p == "/proc/stat" else MEM) if str(p).startswith("/proc/") else real(p, *a, **k))


def test_the_load_is_the_time_worked_since_the_last_read_and_the_memory_that_cannot_be_had_back(monkeypatch):
    _proc(monkeypatch, list(STAT))
    monkeypatch.setattr(machine, "_before", None)
    first = machine.read()
    assert first == {"cpu": None, "ram_used": 48000000 * 1024, "ram_total": 64000000 * 1024, "swap_used": 2000000 * 1024, "swap_total": 8000000 * 1024}
    assert machine.read()["cpu"] == 66.7  # 400 of the 600 since: idle and waiting on a disk are not work
    assert machine.last["cpu"] == 66.7


def test_a_machine_that_does_not_say_shows_nothing(monkeypatch):
    def gone(p, *a, **k):
        raise FileNotFoundError(p)
    monkeypatch.setattr(builtins, "open", gone)
    assert machine.read() is None


def test_the_worker_says_each_new_read_and_nothing_when_the_setting_is_off(monkeypatch):
    from app import events, prefs
    from app.background import machine as bg
    said = []
    monkeypatch.setattr(events, "emit", lambda name, *a, **d: said.append((name, d)))
    reads = iter([{"cpu": 1.0, "ram_used": 1, "ram_total": 2}, {"cpu": 1.0, "ram_used": 1, "ram_total": 2}, {"cpu": 5.0, "ram_used": 1, "ram_total": 2}])

    def read():
        machine.last = next(reads)
        return machine.last
    monkeypatch.setattr(machine, "read", read)
    monkeypatch.setattr(machine, "last", None)
    monkeypatch.setattr(bg, "_disks_at", bg.time.monotonic())  # (the disks are read on their own clock: their own test)
    on = [True]
    monkeypatch.setattr(prefs, "now", lambda: type("P", (), {"comfy": type("C", (), {"machine": type("M", (), {"load": on[0]})})}))
    bg._run(); bg._run(); bg._run()
    assert [d["cpu"] for _, d in said] == [1.0, 5.0]  # the same figures twice are said once
    on[0] = False
    bg._run()
    assert machine.last is None and len(said) == 2
