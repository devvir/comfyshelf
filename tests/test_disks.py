"""app/disks.py: one entry per disk, however many of ComfyShelf's folders are on it; fullest first."""
from app import disks


def test_folders_on_one_disk_are_one_entry_named_by_both_and_the_fullest_disk_comes_first(monkeypatch, tmp_path):
    a, b, c = tmp_path / "out", tmp_path / "data", tmp_path / "models"
    for d in (a, b, c):
        d.mkdir()
    monkeypatch.setattr(disks, "_places", lambda: [("Output", a), ("ComfyShelf data", b), ("Output", a / "sub"), ("Models", c)])
    got = disks.read()
    assert len(got) == 1  # the three folders share tmp_path's disk; the missing folder is left out
    assert got[0]["holds"] == ["Output", "ComfyShelf data", "Models"]
    assert 0 <= got[0]["free"] <= got[0]["total"] and "path" not in got[0]

    class St:
        def __init__(self, dev):
            self.st_dev = dev

    class Vfs:
        def __init__(self, total, free):
            self.f_blocks, self.f_bavail, self.f_frsize = total, free, 1

    devs = {str(a): (1, Vfs(100, 90)), str(b): (2, Vfs(100, 5)), str(c): (1, Vfs(100, 90))}
    monkeypatch.setattr(disks.os, "stat", lambda p: St(devs[str(p)][0]))
    monkeypatch.setattr(disks.os, "statvfs", lambda p: devs[str(p)][1])
    monkeypatch.setattr(disks, "_places", lambda: [("Output", a), ("ComfyShelf data", b), ("Models", c)])
    got = disks.read()
    assert [d["holds"] for d in got] == [["ComfyShelf data"], ["Output", "Models"]]  # 95% full before 10%


def test_the_route_answers_the_disks(monkeypatch):
    from fastapi.testclient import TestClient

    import app.web as web
    monkeypatch.setattr(disks, "last", [{"holds": ["Output"], "total": 10, "free": 4}])
    with TestClient(web.app) as c:
        assert c.get("/api/machine/disks").json() == [{"holds": ["Output"], "total": 10, "free": 4}]


def test_the_system_disk_is_one_of_them_and_holds_the_queue_when_it_is_full(monkeypatch):
    """Docker keeps every container and image on the system disk. Full, no engine can start, and nothing ComfyShelf
    showed said so: the bar had the data disk, with room to spare."""
    from app import room
    assert (disks.SYSTEM, disks.Path("/")) in disks._places()
    monkeypatch.setattr(disks, "last", [{"holds": [disks.SYSTEM], "total": 100 * 2**30, "free": 0}, {"holds": ["Output", "ComfyShelf data"], "total": 800 * 2**30, "free": 220 * 2**30}])
    monkeypatch.setattr(room, "_held", None)
    assert "the system (where Docker keeps the engines) is almost full: 0.0 GB free" in room.look()
    monkeypatch.setattr(room, "_held", None)
