"""The model archive: models moved to a folder elsewhere and back, only where the archive's marker is, one at a
time in the background; an archive that cannot be reached is said once, and its moves wait for it."""
from pathlib import Path

import pytest

from app import archive, db


def _put(p: Path, data: bytes = b"m" * 4096) -> Path:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(data)
    return p


@pytest.fixture
def arch(tmp_path, monkeypatch):
    db.init(tmp_path / "t.sqlite")
    models, drive = tmp_path / "models", tmp_path / "drive"
    models.mkdir()
    drive.mkdir()
    monkeypatch.setenv("ARCHIVE_ID", "0123456789abcdef")
    monkeypatch.setenv("ARCHIVE_SUB", "models")
    monkeypatch.setenv("ARCHIVE_DIR", "/mnt/archive/models")
    monkeypatch.setattr(archive, "MOUNT", drive)
    monkeypatch.setattr(archive, "models_dir", lambda: models)
    monkeypatch.setattr(archive, "_forget_lists", lambda: None)
    monkeypatch.setattr(archive, "_reconciled", 0.0)
    monkeypatch.setattr(archive, "_told_unreachable", False)
    told: list = []
    monkeypatch.setattr(archive, "_tell", lambda c, title, body: told.append(body))
    return db.connect(), models, drive / "models", told


def _mount(where: Path) -> None:
    """The archive's drive mounted: its folder with the marker."""
    _put(where / archive.MARKER, b"0123456789abcdef\n")


REL = "diffusion_models/Wan/wan2.2_i2v_high_noise_14B_fp8_scaled.safetensors"


def test_a_model_waits_for_an_unreachable_archive_and_root_is_told_once(arch):
    c, models, where, told = arch
    _put(models / REL)
    assert archive.ask(c, [REL], archive.ARCHIVE) == 1
    archive.work()
    archive.work()
    assert (models / REL).exists() and not where.exists()  # the drive's empty folder is never filled
    assert told == ["The model archive at /mnt/archive/models cannot be reached. 1 model will be moved when it can."]
    assert archive.state(c)["reachable"] is False and archive.state(c)["moves"][0]["error"] is None
    _mount(where)
    archive.work()
    assert not (models / REL).exists() and (where / REL).read_bytes() == b"m" * 4096
    assert archive.archived(c)[REL]["size"] == 4096 and archive.state(c)["moves"] == []


def test_archived_then_restored_then_archived_again_without_copying(arch, monkeypatch):
    c, models, where, told = arch
    _mount(where)
    _put(models / REL)
    _put(models / REL.replace(".safetensors", ".preview.png"), b"p")  # what goes with it
    archive.ask(c, [REL], archive.ARCHIVE)
    archive.work()
    assert not (models / REL).exists() and (where / REL.replace(".safetensors", ".preview.png")).exists()
    assert not (models / REL.replace(".safetensors", ".preview.png")).exists()
    assert archive.find(c, "wan2.2_i2v_high_noise_14B_fp8_scaled.safetensors") == REL  # by the name a workflow gives it
    assert archive.find(c, "Wan/wan2.2_i2v_high_noise_14B_fp8_scaled.safetensors") == REL
    archive.ask(c, [REL], archive.RESTORE)
    archive.work()
    assert (models / REL).read_bytes() == b"m" * 4096 and (where / REL).exists()  # the archive keeps its copy
    copied: list = []
    monkeypatch.setattr(archive, "_copy", lambda *a: copied.append(a))
    archive.ask(c, [REL], archive.ARCHIVE)
    archive.work()
    assert not (models / REL).exists() and copied == []  # the same file is there: only removed from the models folder


def test_moves_that_cannot_be_done_say_why_and_are_not_tried_again_until_asked(arch):
    c, models, where, told = arch
    _mount(where)
    _put(models / REL, b"one" * 100)
    _put(where / REL, b"two" * 100)
    gone = "checkpoints/SDXL/gone.safetensors"
    archive.ask(c, [REL, gone, "../etc/passwd"], archive.ARCHIVE)
    archive.work()
    errors = {m["rel"]: m["error"] for m in archive.state(c)["moves"]}
    assert errors == {REL: "The archive has a different file of the same name. Rename one of the two files.",
                      gone: "This file is no longer in the models folder."}
    assert (models / REL).read_bytes() == b"one" * 100  # nothing removed
    archive.dismiss(c, [REL, gone])
    assert archive.state(c)["moves"] == []


def test_a_model_a_queued_job_uses_is_not_archived(arch):
    c, models, where, told = arch
    _mount(where)
    _put(models / REL)
    from app import jobqueue
    jobqueue.add(c, {"1": {"class_type": "UNETLoader", "inputs": {"unet_name": "Wan/wan2.2_i2v_high_noise_14B_fp8_scaled.safetensors"}}})
    archive.ask(c, [REL], archive.ARCHIVE)
    archive.work()
    assert (models / REL).exists() and "1 queued job uses this model" in archive.state(c)["moves"][0]["error"]


def test_files_put_in_the_archive_by_hand_are_listed(arch):
    c, models, where, told = arch
    _mount(where)
    _put(where / "loras" / "SDXL" / "style.safetensors")
    _put(where / "loras" / "SDXL" / "half.safetensors.part")  # a copy cut short: not a model
    archive.work()
    assert list(archive.archived(c)) == ["loras/SDXL/style.safetensors"]

