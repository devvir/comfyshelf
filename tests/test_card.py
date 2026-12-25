"""What a job takes of a card's memory, worked out from its workflow and files (app/card.py)."""
import json
import time
from pathlib import Path

from app import card, dispatch, jobqueue
from tests.test_queue import graph, two  # noqa: F401

GB = 2 ** 30
ROOT = Path(__file__).resolve().parent.parent


def file(at: Path, size: int) -> Path:
    at.parent.mkdir(parents=True, exist_ok=True)
    with open(at, "wb") as f:
        f.truncate(size)  # a hole: no disk taken
    return at


def video(width=832, height=480, length=81, cfg=1.0) -> dict:
    return {"1": {"class_type": "WanImageToVideo", "inputs": {"width": width, "height": height, "length": length}},
            "2": {"class_type": "KSampler", "inputs": {"cfg": cfg}}}


def test_a_job_takes_what_its_largest_step_takes_not_the_sum_of_its_files(tmp_path):
    files = {file(tmp_path / "diffusion_models/high.safetensors", 14 * GB): "wan", file(tmp_path / "diffusion_models/low.safetensors", 14 * GB): "wan",
             file(tmp_path / "text_encoders/umt5.safetensors", 7 * GB): None, file(tmp_path / "vae/wan.safetensors", GB // 4): None}
    five = card.estimate(files, video())
    assert 19 * GB < five < 22 * GB  # one model and its room to work: not 35 GB of files, which no single card had
    assert card.estimate(files, video(length=161)) > five + 4 * GB       # a longer video takes more room
    assert card.estimate(files, video(1280, 720)) > five + 6 * GB        # and a larger one
    assert card.estimate(files, video(cfg=3.5)) > five + 4 * GB          # with a negative prompt, twice
    assert card.estimate({tmp_path / "gone.safetensors": "wan"}, video()) is None


def test_a_size_taken_from_a_file_is_the_usual_one():
    assert card.makes({"1": {"class_type": "WanImageToVideo", "inputs": {"width": ["9", 0], "height": ["9", 1], "length": 81}}}) == (832 * 480, 81, 1)
    assert card.makes({"1": {"class_type": "ImageScaleToTotalPixels", "inputs": {"megapixels": 0.5}}, "2": {"class_type": "KSampler", "inputs": {"cfg": 7}}})[::2] == (524288, 2)
    assert card.makes({}) == (1024 * 1024, 1, 1)


def test_an_engine_at_rest_is_emptied_for_the_job_another_takes(two, monkeypatch):  # noqa: F811
    """Two cards, the machine's memory short: the one at rest still held its last models, and the other's job had
    to make do with what was left."""
    c, fcs, all_ = two
    for fc, held in zip(fcs, (3, 30)):
        fc.run_seconds = 30
        fc.state = {"card": {"free": 24 * GB, "total": 32 * GB, "peak": 0}, "loaded": [], "ram": held * GB}
    emptied = []
    monkeypatch.setattr("app.speed.free", lambda e: emptied.append(e.id))
    monkeypatch.setattr(jobqueue, "_emptied_at", {})
    monkeypatch.setattr(jobqueue, "_memory", lambda policy_margin=0.0: dispatch.Memory(free=20 * GB, total=64 * GB))
    monkeypatch.setattr(jobqueue, "_ram", lambda c, pid, where=None: 40 * GB)
    jobqueue.add(c, graph(1))
    jobqueue.set_paused(c, False)
    for _ in range(3):  # asked once, however often the worker looks
        jobqueue.tick(c, all_)
    end = time.time() + 5
    while not emptied and time.time() < end:
        time.sleep(0.02)
    assert emptied == ["gpu1"]


def test_every_template_has_an_estimate():
    """Nothing a workflow may say makes the reckoning fail: the queue's worker asks it of every job."""
    for f in (ROOT / "app/recipes").rglob("*.json"):
        g = json.loads(f.read_text())
        if isinstance(g, dict) and all(isinstance(n, dict) and "class_type" in n for n in g.values()):
            pixels, frames, twice = card.makes(g)
            assert pixels > 0 and frames >= 1 and twice in (1, 2), f
