"""The model archive: models moved to a folder elsewhere and back, only where the archive's marker is, one at a
time in the background; an archive that cannot be reached is said once, and its moves wait for it."""
from pathlib import Path

import pytest

from app import archive, db

APPLY_FOLDER = archive._apply_folder


def _st(data: bytes) -> bytes:
    """A whole .safetensors file holding data as one tensor."""
    import json
    import struct
    head = json.dumps({"t": {"dtype": "U8", "shape": [len(data)], "data_offsets": [0, len(data)]}}).encode()
    return struct.pack("<Q", len(head)) + head + data


def _put(p: Path, data: bytes = b"m" * 4096) -> Path:
    """A model file: a whole .safetensors one around data (as a downloaded model is)."""
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(_st(data) if p.suffix == ".safetensors" else data)
    return p


@pytest.fixture
def arch(tmp_path, monkeypatch):
    db.release()  # a database of its own: not the connection an earlier test left open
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
    monkeypatch.setattr(archive, "_limit_checked", 0.0)
    monkeypatch.setattr(archive, "_folder_asked", [None, 0.0])
    monkeypatch.setattr(archive, "_folder_told", None)
    monkeypatch.setattr(archive, "_apply_folder", lambda c: None)  # the folder of Settings: its own test
    monkeypatch.setattr(archive, "copy_all", lambda: False)  # each test says when it wants every model copied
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
    assert not (models / REL).exists() and (where / REL).read_bytes() == _st(b"m" * 4096)
    assert archive.archived(c)[REL]["size"] == len(_st(b"m" * 4096)) and archive.state(c)["moves"] == []


def test_archived_then_restored_then_archived_again_without_copying(arch, monkeypatch):
    c, models, where, told = arch
    monkeypatch.setattr(archive, "copy_all", lambda: True)  # restoring is a copy: the archive keeps its own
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
    assert (models / REL).read_bytes() == _st(b"m" * 4096) and (where / REL).exists()  # the archive keeps its copy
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
    assert (models / REL).read_bytes() == _st(b"one" * 100)  # nothing removed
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



def test_over_the_limit_the_models_unused_longest_are_archived_but_never_kept_ones(arch, monkeypatch):
    c, models, where, told = arch
    _mount(where)
    import os
    for i, name in enumerate(["old", "kept", "used", "fresh"]):
        p = _put(models / "checkpoints" / "SDXL" / f"{name}.safetensors", b"m" * 1000)
        os.utime(p, (1000 + i, 1000 + i))  # when each arrived
    import time
    os.utime(models / "checkpoints" / "SDXL" / "fresh.safetensors", (time.time(), time.time()))  # downloaded just now, never used yet
    _put(models / "vae" / "big.safetensors", b"v" * 1000)  # use not told by the images: never archived by the limit
    monkeypatch.setattr(archive, "last_used", lambda c: {"used": 2000})
    one = len(_st(b"m" * 1000))  # each file's size, header included
    monkeypatch.setattr(archive, "limit_bytes", lambda: 3 * one)
    archive.keep(c, ["SDXL/kept.safetensors"], True)
    archive.work()
    left = sorted(p.name for p in models.rglob("*.safetensors"))
    assert left == ["big.safetensors", "fresh.safetensors", "kept.safetensors"]  # "old" then "used" (used long ago) went
    assert sorted(archive.archived(c)) == ["checkpoints/SDXL/old.safetensors", "checkpoints/SDXL/used.safetensors"]
    sp = archive.state(c)["space"]
    assert (sp["total"], sp["limit"], sp["kept"], sp["kept_over"]) == (3 * one, 3 * one, one, False)
    monkeypatch.setattr(archive, "limit_bytes", lambda: 500)
    assert archive.state(c)["space"]["kept_over"] is True  # the kept models alone take more than the limit: the page warns


def test_a_folder_that_could_not_be_set_is_shown_said_once_and_tried_again_every_minute(arch, monkeypatch):
    c, models, where, told = arch
    from app import manager, prefs
    asked: list = []
    monkeypatch.setattr(manager, "archive_folder", lambda f: asked.append(f))
    monkeypatch.setattr(manager, "follow", lambda: None)
    monkeypatch.setattr(manager, "build_status", lambda: {"task": "archive", "running": False, "ok": False,
                                                          "log": ["The folder /mnt/other does not exist. If it is on a drive that is not mounted, mount the drive first.", ""]})
    monkeypatch.setattr(archive, "_apply_folder", APPLY_FOLDER)
    prefs.put("models.archive.folder", "/mnt/other/")
    clock = [1000.0]
    monkeypatch.setattr(archive.time, "time", lambda: clock[0])
    monkeypatch.setattr(archive, "_folder_asked", [None, 0.0])
    monkeypatch.setattr(archive, "_folder_failed", {})
    monkeypatch.setattr(archive, "_folder_told", None)
    said = "The folder /mnt/other does not exist. If it is on a drive that is not mounted, mount the drive first."
    assert archive.state(c)["setting"] == {"folder": "/mnt/other", "error": None}  # shown before it is even asked
    archive.work()
    archive.work()
    archive.work()
    assert asked == ["/mnt/other"] and told == [said]
    assert archive.state(c)["setting"] == {"folder": "/mnt/other", "error": said}
    clock[0] += archive.RETRY + 1  # a minute on: the drive may be mounted, the folder made
    archive.work()
    archive.work()
    assert asked == ["/mnt/other", "/mnt/other"] and told == [said]  # tried again, told once


def test_every_model_is_copied_to_the_archive_or_space_is_divided(arch, monkeypatch):
    """Copy every model (the default): each model gets a copy in the archive and stays; restoring keeps the
    archive's. Off: restoring takes the model out of the archive."""
    c, models, where, told = arch
    monkeypatch.setattr(archive, "copy_all", lambda: True)
    _mount(where)
    _put(models / REL)
    lora = _put(models / "loras" / "SDXL" / "style.safetensors")
    archive.work()
    assert (where / REL).exists() and (where / "loras" / "SDXL" / "style.safetensors").exists() and (models / REL).exists() and lora.exists()
    assert sorted(archive.archived(c)) == ["diffusion_models/Wan/wan2.2_i2v_high_noise_14B_fp8_scaled.safetensors", "loras/SDXL/style.safetensors"]
    monkeypatch.setattr(archive, "copy_all", lambda: False)
    archive.ask(c, [REL], archive.ARCHIVE)
    archive.work()
    archive.ask(c, [REL], archive.RESTORE)
    archive.work()
    assert (models / REL).exists() and not (where / REL).exists() and REL not in archive.archived(c)


def test_a_copy_cut_short_is_never_restored_and_is_replaced_by_a_whole_one(arch, monkeypatch):
    """An archived file shorter than its header says (copied in by hand, and the copy stopped) under its full name:
    shown as incomplete, not restored, and copied over whole when the models folder has the model."""
    c, models, where, told = arch
    monkeypatch.setattr(archive, "copy_all", lambda: True)
    _mount(where)
    whole = _st(b"m" * 4096)
    (where / REL).parent.mkdir(parents=True, exist_ok=True)
    (where / REL).write_bytes(whole[:-100])
    archive.work()
    assert archive.archived(c)[REL]["complete"] is False
    archive.ask(c, [REL], archive.RESTORE)
    archive.work()
    assert not (models / REL).exists() and "incomplete" in archive.state(c)["moves"][0]["error"]
    _put(models / REL)  # the model downloaded again: archiving it copies it over the broken one
    archive.ask(c, [REL], archive.ARCHIVE)
    archive.work()
    assert (where / REL).read_bytes() == whole and archive.archived(c)[REL]["complete"] is True and not (models / REL).exists()


def test_two_files_of_the_same_name_and_size_are_told_apart_by_their_content(arch, monkeypatch):
    """The same size, start and end, one byte apart in the middle: a different file, so neither is deleted."""
    c, models, where, told = arch
    monkeypatch.setattr(archive, "copy_all", lambda: True)
    _mount(where)
    a = bytearray(b"m" * (5 << 20))
    _put(models / REL, bytes(a))
    a[len(a) // 2] = ord("x")
    _put(where / REL, bytes(a))
    archive.ask(c, [REL], archive.ARCHIVE)
    archive.work()
    assert (models / REL).exists() and "different file" in archive.state(c)["moves"][0]["error"]


def test_archived_files_are_hashed_in_the_background_and_a_copy_keeps_the_hash_it_made(arch, monkeypatch):
    import hashlib
    c, models, where, told = arch
    _mount(where)
    _put(where / "loras" / "Wan" / "by_hand.safetensors")  # put there by hand: hashed when nothing else waits
    _put(models / REL)
    archive.ask(c, [REL], archive.ARCHIVE)
    archive.work()
    got = dict(c.execute("SELECT rel, sha256 FROM model_archive").fetchall())
    assert got[REL] == hashlib.sha256((where / REL).read_bytes()).hexdigest()  # made while copying
    assert got["loras/Wan/by_hand.safetensors"] == hashlib.sha256((where / "loras/Wan/by_hand.safetensors").read_bytes()).hexdigest()


def test_every_model_a_job_loaded_counts_as_used_the_second_model_and_loras_too(arch):
    """A Wan 2.2 video: its low-noise model and its LoRAs made it too, so none of them is "never used" (which the
    size limit would archive first)."""
    import json
    c, models, where, told = arch
    graph = {"1": {"class_type": "UNETLoader", "inputs": {"unet_name": "Wan/remix_high_v3.safetensors"}},
             "2": {"class_type": "UNETLoader", "inputs": {"unet_name": "Wan/remix_low_v3.safetensors"}},
             "3": {"class_type": "LoraLoaderModelOnly", "inputs": {"lora_name": "Wan/lightx2v_low.safetensors", "strength_model": 1}},
             "4": {"class_type": "KSampler", "inputs": {"sampler_name": "euler"}}}
    c.execute("INSERT INTO images (sha256, size, mtime_ns, path, made_at, graph_json, has_meta) VALUES ('x', 1, 1, 'v.mp4', 5000, ?, 1)",
              (json.dumps(graph),))
    c.commit()
    archive.work()  # no archive set: Last used is read all the same
    used = archive.last_used(c)
    assert {k: used.get(k) for k in ("remix_high_v3", "remix_low_v3", "lightx2v_low")} == {"remix_high_v3": 5000, "remix_low_v3": 5000, "lightx2v_low": 5000}
    assert "euler" not in used


def test_the_size_limit_never_archives_a_model_used_lately_nor_before_every_use_is_read(arch, monkeypatch):
    """A model used yesterday stays, however far over the limit; and the limit waits until every image's use has
    been read (else a model used yesterday by a job not read yet looks unused)."""
    import os
    import time
    c, models, where, told = arch
    _mount(where)
    for name in ("yesterday", "long_ago"):
        p = _put(models / "checkpoints" / "SDXL" / f"{name}.safetensors", b"m" * 1000)
        os.utime(p, (1000, 1000))
    monkeypatch.setattr(archive, "limit_bytes", lambda: 1)
    monkeypatch.setattr(archive, "last_used", lambda c: {"yesterday": time.time() - 86400, "long_ago": 2000})
    monkeypatch.setattr(archive, "use_read", lambda c: False)
    archive.work()
    assert archive.state(c)["moves"] == []  # not yet: the use of every image is not read
    monkeypatch.setattr(archive, "use_read", lambda c: True)
    monkeypatch.setattr(archive, "_limit_checked", 0.0)
    archive.work()
    assert sorted(archive.archived(c)) == ["checkpoints/SDXL/long_ago.safetensors"]


def test_a_model_loaded_from_the_archive_is_restored_after_without_holding_the_job(arch):
    """The engine reads the archive's folders too: a job naming an archived model is sent at once, and the model is
    then asked back into the models folder, as a model in use."""
    c, models, where, told = arch
    _mount(where)
    _put(where / REL)
    archive.work()
    graph = {"1": {"class_type": "UNETLoader", "inputs": {"unet_name": "Wan/wan2.2_i2v_high_noise_14B_fp8_scaled.safetensors"}}}
    assert archive.used(c, graph) == [REL]
    assert [(m["rel"], m["action"], m["why"]) for m in archive.state(c)["moves"]] == [(REL, "restore", "used")]
    archive.work()
    assert (models / REL).exists() and archive.used(c, graph) == []  # in the models folder now: nothing more to bring
