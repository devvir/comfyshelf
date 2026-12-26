"""The model archive: models moved to a folder elsewhere and back, only where the archive's marker is, one at a
time in the background; an archive that cannot be reached is said once, and its moves wait for it."""
from pathlib import Path

import pytest

from app import archive, db, folders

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
    monkeypatch.setenv("MODELS2_ID", "0123456789abcdef")  # folder 2: the store, an archive (a test turns it to a backup)
    monkeypatch.setenv("MODELS2_SUB", "models")
    monkeypatch.setenv("MODELS2_DIR", "/mnt/archive/models")
    monkeypatch.setenv("MODELS2_ROLE", "archive")
    monkeypatch.delenv("MODELS3_ID", raising=False)
    monkeypatch.setattr(folders, "MOUNTS", {2: drive, 3: tmp_path / "drive3"})
    monkeypatch.setattr(folders, "builtin_dir", lambda: models)
    from app import prefs
    prefs.put("models.folder2.folder", "/mnt/archive/models")
    prefs.put("models.folder2.role", "archive")
    monkeypatch.setattr(archive, "unreadable", {})
    monkeypatch.setattr(archive, "_forget_lists", lambda: None)
    monkeypatch.setattr(archive, "_reconciled", 0.0)
    monkeypatch.setattr(archive, "_told_unreachable", False)
    monkeypatch.setattr(archive, "_limit_checked", 0.0)
    monkeypatch.setattr(archive, "folder_setting", archive.HostSetting("folder", archive._ask_folder, archive.folder_setting.tell, "archive.changed",
                                                                       archive.folder_setting.failed_text))
    monkeypatch.setattr(archive, "_apply_folder", lambda c: None)  # the folder of Settings: its own test
    told: list = []
    monkeypatch.setattr(archive, "_tell", lambda c, title, body: told.append(body))
    return db.connect(), models, drive / "models", told


def _mount(where: Path) -> None:
    """The archive's drive mounted: its folder with the marker."""
    _put(where / folders.MARKER, b"0123456789abcdef\n")


REL = "diffusion_models/Wan/wan2.2_i2v_high_noise_14B_fp8_scaled.safetensors"


def test_a_model_waits_for_an_unreachable_archive_and_root_is_told_once(arch):
    c, models, where, told = arch
    _put(models / REL)
    assert archive.ask(c, [REL], archive.ARCHIVE) == 1
    archive.work()
    archive.work()
    assert (models / REL).exists() and not where.exists()  # the drive's empty folder is never filled
    assert told == ["The archive folder at /mnt/archive/models cannot be reached. 1 model will be moved when it can be."]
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
    assert errors == {REL: "The archive folder has a different file of the same name. Rename one of the two files.",
                      gone: "This file is no longer in a main model folder."}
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



def test_over_the_limit_the_models_unused_longest_are_archived_however_recent_but_never_kept_ones(arch, monkeypatch):
    c, models, where, told = arch
    import time
    real = archive._seen  # each there long ago, but fresh: downloaded just now, never used yet
    monkeypatch.setattr(archive, "_seen", lambda c: {k: time.time() if k == "fresh" else 1000.0 for k in real(c)})
    _mount(where)
    import os
    for i, name in enumerate(["old", "kept", "used", "fresh"]):
        p = _put(models / "checkpoints" / "SDXL" / f"{name}.safetensors", b"m" * 1000)
        os.utime(p, (1000 + i, 1000 + i))
    _put(models / "upscale_models" / "big.safetensors", b"v" * 1000)  # an upscaler used lately: its use is told too
    monkeypatch.setattr(archive, "last_used", lambda c: {"used": 2000, "big": time.time()})
    one = len(_st(b"m" * 1000))  # each file's size, header included
    monkeypatch.setattr(folders.Folder, "max_bytes", lambda f: 3 * one if f.slot == 1 else 0)
    archive.keep(c, ["SDXL/kept.safetensors"], True)
    archive.work()
    left = sorted(p.name for p in models.rglob("*.safetensors"))
    assert left == ["big.safetensors", "fresh.safetensors", "kept.safetensors"]  # "old" then "used" (used long ago) went
    assert sorted(archive.archived(c)) == ["checkpoints/SDXL/old.safetensors", "checkpoints/SDXL/used.safetensors"]
    sp = archive.state(c)["folders"][0]
    assert (sp["slot"], sp["role"], sp["total"], sp["limit"], sp["kept"], sp["kept_over"]) == (1, "main", 3 * one, 3 * one, one, False)
    monkeypatch.setattr(folders.Folder, "max_bytes", lambda f: 500 if f.slot == 1 else 0)
    sp = archive.state(c)["folders"][0]
    assert sp["kept_over"] is True  # the kept models alone take more than the max size: the page warns
    # the size alone decides: the fresh one and the upscaler, added or used today, would go too; only the kept one stays
    assert (sp["held_kept"], sp["stays_over"]) == (1, one) and "held_recent" not in sp
    monkeypatch.setattr(folders.Folder, "max_bytes", lambda f: one if f.slot == 1 else 0)
    monkeypatch.setattr(archive, "_limit_checked", 0.0)
    archive.work()
    assert sorted(p.name for p in models.rglob("*.safetensors")) == ["kept.safetensors"]
    assert "checkpoints/SDXL/fresh.safetensors" in archive.archived(c) and "upscale_models/big.safetensors" in archive.archived(c)


def test_a_folder_that_could_not_be_set_is_shown_said_once_and_tried_again_every_minute(arch, monkeypatch):
    c, models, where, told = arch
    from app import manager, prefs
    asked: list = []
    monkeypatch.setattr(manager, "models_folder", lambda slot, f, role: asked.append((slot, f, role)))
    monkeypatch.setattr(manager, "follow", lambda: None)
    monkeypatch.setattr(manager, "build_status", lambda: {"task": "folder", "running": False, "ok": False,
                                                          "log": ["The folder /mnt/other does not exist. If it is on a drive that is not mounted, mount the drive first.", ""]})
    monkeypatch.setattr(archive, "_apply_folder", APPLY_FOLDER)
    prefs.put("models.folder2.folder", "/mnt/other/")
    clock = [1000.0]
    from app import host_setting
    monkeypatch.setattr(host_setting.time, "time", lambda: clock[0])
    said = "The folder /mnt/other does not exist. If it is on a drive that is not mounted, mount the drive first."
    assert archive.state(c)["setting"] == {"slot": 2, "folder": "/mnt/other", "role": "archive", "error": None}  # shown before it is even asked
    archive.work()
    archive.work()
    archive.work()
    assert asked == [(2, "/mnt/other", "archive")] and told == [said]
    assert archive.state(c)["setting"] == {"slot": 2, "folder": "/mnt/other", "role": "archive", "error": said}
    clock[0] += host_setting.RETRY + 1  # a minute on: the drive may be mounted, the folder made
    archive.work()
    archive.work()
    assert asked == [(2, "/mnt/other", "archive")] * 2 and told == [said]  # tried again, told once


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
    monkeypatch.setattr(archive, "verify", lambda: True)  # Verify stored files in the background: on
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


def test_the_size_limit_moves_the_least_recently_used_first_however_recent_but_only_once_every_use_is_read(arch, monkeypatch):
    """The size alone decides: the model unused longest goes first, and one used yesterday goes too when the size
    needs it. The limit waits until every image's use has been read (else a model used yesterday by a job not read
    yet looks unused)."""
    import os
    import time
    c, models, where, told = arch
    _arrived_long_ago(monkeypatch)
    _mount(where)
    for name in ("yesterday", "long_ago"):
        p = _put(models / "checkpoints" / "SDXL" / f"{name}.safetensors", b"m" * 1000)
        os.utime(p, (1000, 1000))
    one = len(_st(b"m" * 1000))
    monkeypatch.setattr(folders.Folder, "max_bytes", lambda f: one if f.slot == 1 else 0)  # room for one of the two
    monkeypatch.setattr(archive, "last_used", lambda c: {"yesterday": time.time() - 86400, "long_ago": 2000})
    monkeypatch.setattr(archive, "use_read", lambda c: False)
    archive.work()
    assert archive.state(c)["moves"] == []  # not yet: the use of every image is not read
    monkeypatch.setattr(archive, "use_read", lambda c: True)
    monkeypatch.setattr(archive, "_limit_checked", 0.0)
    archive.work()
    assert sorted(archive.archived(c)) == ["checkpoints/SDXL/long_ago.safetensors"]  # enough: the other stays
    monkeypatch.setattr(folders.Folder, "max_bytes", lambda f: 1 if f.slot == 1 else 0)  # room for none
    monkeypatch.setattr(archive, "_limit_checked", 0.0)
    archive.work()
    assert sorted(archive.archived(c)) == ["checkpoints/SDXL/long_ago.safetensors", "checkpoints/SDXL/yesterday.safetensors"]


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


def test_a_model_an_engine_is_loading_from_the_store_is_copied_back_only_once_the_job_has_it(arch):
    """Two readers at once would have a rotating drive go back and forth: the copy waits for the job's first step
    (or its end), and does not wait for a job that is gone."""
    c, models, where, told = arch
    _mount(where)
    _put(where / REL)
    archive.work()
    from app import jobqueue
    graph = {"1": {"class_type": "UNETLoader", "inputs": {"unet_name": "Wan/wan2.2_i2v_high_noise_14B_fp8_scaled.safetensors"}}}
    job = jobqueue.add(c, graph)
    job = job if isinstance(job, str) else c.execute("SELECT id FROM queue ORDER BY rowid DESC LIMIT 1").fetchone()[0]
    assert archive.used(c, graph, job) == [REL]
    archive.work()
    assert not (models / REL).exists() and archive.state(c)["moves"][0]["error"] is None  # still asked for, not yet copied
    archive.loaded(job)
    archive.work()
    assert (models / REL).exists()
    (models / REL).unlink()  # and a job that ended unheard holds nothing
    _put(where / REL)
    archive.work()
    assert archive.used(c, graph, "gone") == [REL]
    archive.work()
    assert (models / REL).exists()


def _arrived_long_ago(monkeypatch):
    """Every model in the mains first seen long ago (as on an install that has run for a while)."""
    real = archive._seen
    monkeypatch.setattr(archive, "_seen", lambda c: {k: 1000.0 for k in real(c)})


def _second_main(tmp: Path, monkeypatch) -> Path:
    """Folder 3: a second main (another SSD), its marker in place."""
    monkeypatch.setenv("MODELS3_ID", "fedcba9876543210")
    monkeypatch.setenv("MODELS3_SUB", "")
    monkeypatch.setenv("MODELS3_DIR", "/mnt/ssd2")
    monkeypatch.setenv("MODELS3_ROLE", "main")
    from app import prefs
    prefs.put("models.folder3.folder", "/mnt/ssd2")
    prefs.put("models.folder3.role", "main")
    _put(folders.MOUNTS[3] / folders.MARKER, b"fedcba9876543210\n")
    return folders.MOUNTS[3]


def test_folders_are_listed_mains_first_and_a_backup_is_the_store(arch, monkeypatch):
    c, models, where, told = arch
    monkeypatch.setenv("MODELS2_ROLE", "backup")
    ssd = _second_main(where.parent.parent, monkeypatch)
    assert [(f.slot, f.role) for f in folders.every()] == [(1, "main"), (3, "main"), (2, "backup")]
    assert folders.store().slot == 2 and archive.copy_all() is True  # a backup keeps a copy of every model
    _mount(where)
    _put(ssd / "loras" / "SDXL" / "style.safetensors")
    disk = archive.on_disk()
    assert disk["loras/SDXL/style.safetensors"]["folder"].slot == 3  # the second main's models count as installed


def test_a_full_main_pushes_out_to_the_store_and_a_model_used_comes_back_to_a_main_with_room(arch, monkeypatch):
    """Each main has its own max size. A model brought back goes to the first main with room for it."""
    import os
    c, models, where, told = arch
    _arrived_long_ago(monkeypatch)
    _mount(where)
    ssd = _second_main(where.parent.parent, monkeypatch)
    for name in ("a", "b"):
        os.utime(_put(models / "checkpoints" / "SDXL" / f"{name}.safetensors", b"m" * 1000), (1000, 1000))
    one = len(_st(b"m" * 1000))
    monkeypatch.setattr(folders.Folder, "max_bytes", lambda f: one if f.slot == 1 else 0)
    monkeypatch.setattr(archive, "last_used", lambda c: {"a": 2000, "b": 1500})
    archive.work()
    assert sorted(archive.archived(c)) == ["checkpoints/SDXL/b.safetensors"]  # unused longest, out of the full main only
    archive.ask(c, ["checkpoints/SDXL/b.safetensors"], archive.RESTORE)
    archive.work()
    assert (ssd / "checkpoints" / "SDXL" / "b.safetensors").exists()  # the built-in folder is full: the second main has room
    assert not (models / "checkpoints" / "SDXL" / "b.safetensors").exists()


def test_with_a_backup_a_model_pushed_out_is_only_deleted_from_its_main(arch, monkeypatch):
    c, models, where, told = arch
    monkeypatch.setenv("MODELS2_ROLE", "backup")
    _mount(where)
    _put(models / REL)
    archive.work()  # (every model is copied to the backup, in the background)
    monkeypatch.setattr(archive, "_limit_checked", 0.0)
    archive.work()
    assert (where / REL).exists() and (models / REL).exists()
    archive.ask(c, [REL], archive.ARCHIVE)
    archive.work()
    assert not (models / REL).exists() and (where / REL).exists()
    archive.ask(c, [REL], archive.RESTORE)
    archive.work()
    assert (models / REL).exists() and (where / REL).exists()  # brought back: the backup keeps its copy


def test_a_stored_file_that_cannot_be_read_is_set_aside_and_said_once(arch, monkeypatch):
    c, models, where, told = arch
    monkeypatch.setattr(archive, "verify", lambda: True)  # Verify stored files in the background: on
    _mount(where)
    _put(where / "loras" / "SDXL" / "locked.safetensors")
    _put(where / "loras" / "SDXL" / "fine.safetensors")
    from app import model_check
    real = model_check.sha256

    def sha(p, every=lambda n: None):
        if p.name == "locked.safetensors":
            raise PermissionError(13, "Permission denied")
        return real(p, every)
    monkeypatch.setattr(model_check, "sha256", sha)
    archive.work()
    archive.work()
    held = {r["rel"]: r["sha256"] for r in c.execute("SELECT rel, sha256 FROM model_archive")}
    assert held["loras/SDXL/fine.safetensors"] and held["loras/SDXL/locked.safetensors"] is None  # the rest is checked
    assert archive.state(c)["unreadable"] == [{"rel": "loras/SDXL/locked.safetensors", "error": "locked.safetensors could not be read: Permission denied."}]
    assert told == ["locked.safetensors could not be read: Permission denied. The other files are checked meanwhile."]


def test_another_folder_made_the_store_starts_its_list_afresh(arch, monkeypatch):
    c, models, where, told = arch
    _mount(where)
    _put(where / REL)
    archive.work()
    assert list(archive.archived(c)) == [REL]
    monkeypatch.setenv("MODELS2_ROLE", "main")  # folder 2 is a main now, and folder 3 the archive
    monkeypatch.setenv("MODELS3_ID", "fedcba9876543210")
    monkeypatch.setenv("MODELS3_ROLE", "archive")
    _put(folders.MOUNTS[3] / folders.MARKER, b"fedcba9876543210\n")
    archive.work()
    assert archive.archived(c) == {}


def test_two_stores_are_refused(arch, monkeypatch):
    c, models, where, told = arch
    from app import manager, prefs
    asked: list = []
    monkeypatch.setattr(manager, "models_folder", lambda *a: asked.append(a))
    monkeypatch.setattr(archive, "_apply_folder", APPLY_FOLDER)
    prefs.put("models.folder3.folder", "/mnt/b")
    prefs.put("models.folder3.role", "backup")
    archive.work()
    assert asked == [] and archive.state(c)["setting"]["error"] == archive.ONE_STORE


def test_the_archive_settings_become_model_folders(tmp_path):
    """Migration 0060: the archive folder becomes folder 2 (a backup when every model was copied), the size limit
    the built-in folder's max size."""
    import importlib
    import sqlite3
    m = importlib.import_module("app.migrations.0060_model_folders")
    for copy_all, role in (("true", '"backup"'), ("false", '"archive"')):
        c = sqlite3.connect(":memory:")
        c.execute("CREATE TABLE settings (key TEXT PRIMARY KEY, value TEXT)")
        c.executemany("INSERT INTO settings VALUES (?,?)", [("pref:models.archive.folder", '"/mnt/a/shelf"'), ("pref:models.archive.copy_all", copy_all),
                                                             ("pref:models.archive.limit_gb", "500"), ("pref:models.archive.unused_days", "3")])
        m.up(c)
        assert dict(c.execute("SELECT key, value FROM settings")) == {
            "pref:models.folder2.folder": '"/mnt/a/shelf"', "pref:models.folder2.role": role,
            "pref:models.builtin.max_gb": "500", "pref:models.archiving.unused_days": "3"}


def test_empty_files_are_notes_never_copied_nor_listed_and_a_file_removed_leaves_the_list_at_once(arch, monkeypatch):
    """A 0-byte file (a note that a model was tried) is never copied to the backup, listed as stored, or called
    incomplete. A file removed from the store by hand leaves its list in the next round."""
    c, models, where, told = arch
    monkeypatch.setenv("MODELS2_ROLE", "backup")
    _mount(where)
    _put(models / "checkpoints" / "tried" / "note.safetensors", b"")
    (models / "checkpoints" / "tried" / "note.safetensors").write_bytes(b"")
    _put(where / "checkpoints" / "tried" / "old_note.safetensors").write_bytes(b"")  # copied there by an older ComfyShelf
    gone = _put(where / "loras" / "SDXL" / "gone.safetensors")
    archive.work()
    monkeypatch.setattr(archive, "_limit_checked", 0.0)
    archive.work()
    assert not (where / "checkpoints" / "tried" / "note.safetensors").exists()
    assert list(archive.archived(c)) == ["loras/SDXL/gone.safetensors"]
    gone.unlink()
    archive.work()  # the next round, not ten minutes later
    assert archive.archived(c) == {}


def test_an_empty_file_in_any_folder_is_left_out_of_the_engine_s_lists(tmp_path, monkeypatch):
    from app import comfy, folders
    models, store = tmp_path / "models", tmp_path / "store"
    (models / "checkpoints").mkdir(parents=True)
    (store / "checkpoints" / "tried").mkdir(parents=True)
    (store / folders.MARKER).write_text("0123456789abcdef\n")
    (store / "checkpoints" / "tried" / "note.safetensors").write_bytes(b"")
    (store / "checkpoints" / "real.safetensors").write_bytes(b"x")
    for k, v in (("MODELS2_ID", "0123456789abcdef"), ("MODELS2_ROLE", "backup"), ("MODELS2_SUB", "")):
        monkeypatch.setenv(k, v)
    monkeypatch.delenv("MODELS3_ID", raising=False)
    monkeypatch.setattr(folders, "MOUNTS", {2: store, 3: tmp_path / "none"})
    monkeypatch.setattr(folders, "builtin_dir", lambda: models)
    client = comfy.Client("http://127.0.0.1:1", models_dir=models)
    assert client._real("ckpt_name", ["real.safetensors", "tried/note.safetensors"]) == ["real.safetensors"]


def test_model_files_outside_the_kinds_folders_are_not_counted_and_their_folder_is_named(arch):
    """A models folder copied whole into the store (store/models/loras/...) is where ComfyUI does not look: its files
    are never listed as stored, and the page names the folder."""
    c, models, where, told = arch
    _mount(where)
    _put(where / "loras" / "SDXL" / "lcm.safetensors")
    _put(where / "models" / "loras" / "SDXL" / "lcm.safetensors")
    _put(where / "models" / "checkpoints" / "x.safetensors")
    _put(where / "loras" / "SDXL" / "lcm.preview.png", b"p")
    _put(where / "models" / "loras" / "SDXL" / "other.safetensors", b"o" * 100)
    _put(where / "models" / "vae" / "lcm.safetensors", b"different" * 10)
    _put(where / "vae" / "lcm.safetensors", b"v")
    _put(where / "ipadapter" / "ip.safetensors")  # a node pack's folder (the built-in folder has it): a model folder
    (models / "ipadapter").mkdir()
    _put(where / "notes" / "x.safetensors")  # in no model folder
    archive.work()
    assert sorted(archive.archived(c)) == ["ipadapter/ip.safetensors", "loras/SDXL/lcm.safetensors", "vae/lcm.safetensors"]
    assert [(m["name"], m["count"], m["nested"]) for m in archive.state(c)["misplaced"]] == [("models", 4, True), ("notes", 1, False)]
    archive.tidy("notes")  # (not a models folder copied whole: nothing to move)
    archive.tidy("models")
    archive.work()
    assert (where / "checkpoints" / "x.safetensors").exists() and (where / "loras" / "SDXL" / "other.safetensors").exists()
    assert not (where / "models" / "loras").exists()  # the same file (same size) was there already: the copy went
    assert (where / "models" / "vae" / "lcm.safetensors").exists()  # a different file of that name: left, with a choice
    [m] = [m for m in archive.state(c)["misplaced"] if m["name"] == "models"]
    assert (m["count"], m["differ"]) == (1, ["vae/lcm.safetensors"])
    archive.tidy("models")  # (only a file that differs is left: nothing to move)
    assert archive._tidy == set()
    assert "checkpoints/x.safetensors" in archive.archived(c)
    mine = (where / "models" / "vae" / "lcm.safetensors").read_bytes()
    archive.settle(c, "models", "vae/lcm.safetensors", "this")  # this copy replaces the store's
    archive.work()
    assert (where / "vae" / "lcm.safetensors").read_bytes() == mine and not (where / "models").exists()
    assert archive.state(c)["misplaced"] == [m for m in archive.state(c)["misplaced"] if m["name"] == "notes"]


def test_a_damaged_stored_file_can_be_deleted(arch):
    c, models, where, told = arch
    _mount(where)
    p = _put(where / "loras" / "cut.safetensors")
    p.write_bytes(p.read_bytes()[:-10])
    _put(where / "loras" / "cut.preview.png", b"p")
    archive.work()
    assert archive.archived(c)["loras/cut.safetensors"]["complete"] is False
    archive.delete_stored(c, ["loras/cut.safetensors", "../escape"])
    assert archive.archived(c) == {} and not list((where / "loras").iterdir())


def test_a_backup_copy_of_a_file_still_arriving_is_tried_again_once_it_is_whole(arch, monkeypatch):
    c, models, where, told = arch
    monkeypatch.setenv("MODELS2_ROLE", "backup")
    _mount(where)
    p = models / "checkpoints" / "SDXL" / "arriving.safetensors"
    whole = _st(b"m" * 4096)
    p.parent.mkdir(parents=True)
    p.write_bytes(whole[:-100])  # still being copied in, under its own name
    archive.work()
    monkeypatch.setattr(archive, "_limit_checked", 0.0)
    archive.work()
    [m] = archive.state(c)["moves"]
    assert m["error"] == ("arriving.safetensors is shorter than its own header says, so it was not copied to the backup folder. "
                          "If the file is still being copied, it is tried again once the copy has finished.")
    p.write_bytes(whole)
    monkeypatch.setattr(archive, "_limit_checked", 0.0)
    archive.work()
    assert archive.state(c)["moves"] == [] and (where / "checkpoints" / "SDXL" / "arriving.safetensors").read_bytes() == whole


def test_a_file_that_cannot_be_opened_is_not_called_incomplete(tmp_path):
    from app import model_check
    assert model_check.complete(tmp_path / "nowhere.safetensors") is None


def test_stored_files_are_not_read_whole_in_the_background_unless_asked(arch):
    c, models, where, told = arch
    _mount(where)
    _put(where / "loras" / "SDXL" / "style.safetensors")
    archive.work()
    assert c.execute("SELECT sha256 FROM model_archive").fetchone()[0] is None


def test_always_keep_on_a_model_only_the_store_has_brings_it_back(arch):
    c, models, where, told = arch
    _mount(where)
    _put(where / REL)
    archive.work()
    archive.keep(c, [REL.rsplit("/", 1)[-1]], True)
    archive.work()
    assert (models / REL).exists()


def test_the_new_task_note_is_about_the_model_chosen_not_the_workflow_s_own():
    """A workflow that names a model only the backup has, with another model chosen in the window: no note."""
    from types import SimpleNamespace
    from app import generate
    graph = {"1": {"class_type": "UNETLoader", "inputs": {"unet_name": "wan_high.safetensors"}}}
    a = SimpleNamespace(loader=SimpleNamespace(node="1", key="unet_name"))
    chosen = generate._as_chosen(generate.Choice("Wan/remix_high.safetensors", "wan", "own", graph, a))
    assert chosen["1"]["inputs"]["unet_name"] == "Wan/remix_high.safetensors" and graph["1"]["inputs"]["unet_name"] == "wan_high.safetensors"
    assert generate._as_chosen(generate.Choice(None, "wan", "own", graph, a)) is graph


def test_a_model_copied_in_with_an_old_date_counts_as_used_when_it_was_first_seen(arch, monkeypatch):
    """A model copied in keeping its file's date (rsync -a, cp -p) counts as used when ComfyShelf first found it, so it
    is among the last to go. The models there when ComfyShelf first looked (an install, an import) were there long
    before: they go first."""
    import os
    c, models, where, told = arch
    _mount(where)
    os.utime(_put(models / "checkpoints" / "SDXL" / "there_before.safetensors", b"m" * 1000), (1000, 1000))
    c.execute("INSERT INTO model_seen (name, first) VALUES ('there_before', 1000)")  # the first models noted, long ago
    os.utime(_put(models / "checkpoints" / "SDXL" / "copied_in.safetensors", b"m" * 1000), (1000, 1000))  # an old date, found now
    one = len(_st(b"m" * 1000))
    monkeypatch.setattr(folders.Folder, "max_bytes", lambda f: one if f.slot == 1 else 0)  # room for one of the two
    monkeypatch.setattr(archive, "use_read", lambda c: True)
    archive.work()
    archive.work()
    assert list(archive.archived(c)) == ["checkpoints/SDXL/there_before.safetensors"]
    assert (models / "checkpoints" / "SDXL" / "copied_in.safetensors").exists()


def test_always_keep_takes_back_a_move_out_asked_for_the_model(arch):
    c, models, where, told = arch
    _put(models / REL)
    archive.ask(c, [REL], archive.ARCHIVE)
    c.execute("UPDATE model_moves SET error = 'x is incomplete, so it was not archived. Download it again.'")
    archive.keep(c, [REL.rsplit("/", 1)[-1]], True)
    assert archive.state(c)["moves"] == []


def test_moves_failed_by_the_old_check_are_forgotten():
    import importlib
    import sqlite3
    c = sqlite3.connect(":memory:")
    c.execute("CREATE TABLE model_moves (rel TEXT, error TEXT)")
    c.executemany("INSERT INTO model_moves VALUES (?, ?)", [("a", "a.safetensors in the models folder is incomplete, so it was not archived. Download it again."),
                                                           ("b", "There is not enough space."), ("c", None)])
    importlib.import_module("app.migrations.0068_stale_incomplete_moves").up(c)
    assert [r[0] for r in c.execute("SELECT rel FROM model_moves ORDER BY rel")] == ["b", "c"]


def test_models_there_when_comfyshelf_first_looked_move_at_once_and_a_text_encoder_too(arch, monkeypatch):
    """An install, or models copied in before its first look: they were there long before, so a max size lowered
    the same day moves the unused ones at once, text encoders and other kinds whose use the images tell included."""
    c, models, where, told = arch
    _mount(where)
    _put(models / "checkpoints" / "SDXL" / "a.safetensors", b"m" * 1000)
    _put(models / "text_encoders" / "big_encoder.safetensors", b"t" * 3000)
    monkeypatch.setattr(archive, "use_read", lambda c: True)
    one = len(_st(b"m" * 1000))
    monkeypatch.setattr(folders.Folder, "max_bytes", lambda f: one if f.slot == 1 else 0)
    archive.work()
    archive.work()
    assert list(archive.archived(c)) == ["text_encoders/big_encoder.safetensors"]  # the largest unused one: enough


LOOSE, IN = "diffusion_models/fasth3.safetensors", "diffusion_models/MiniMax H3/fasth3.safetensors"


def test_a_model_moved_in_a_main_moves_in_the_backup_too_without_a_second_copy(arch, monkeypatch):
    """A loose model goes into its family's folder: the backup's copy goes there with its picture, not copied again."""
    c, models, where, told = arch
    monkeypatch.setattr(archive, "copy_all", lambda: True)
    _mount(where)
    _put(models / LOOSE)
    archive.ask(c, [LOOSE], archive.COPY)
    archive.work()
    _put(where / "diffusion_models" / "fasth3.preview.png", b"p")
    (models / IN).parent.mkdir()
    (models / LOOSE).rename(models / IN)
    archive.ask(c, [IN], archive.COPY)  # asked for already, before the backup was seen to have it
    monkeypatch.setattr(archive, "_copy", lambda *a: pytest.fail("copied again"))
    archive.work()
    assert not (where / LOOSE).exists() and (where / IN).exists() and (where / "diffusion_models/MiniMax H3/fasth3.preview.png").exists()
    assert set(archive.archived(c)) == {IN} and (models / IN).exists() and not archive.state(c)["moves"]


def test_a_second_copy_left_in_the_backup_is_removed_only_when_every_byte_is_the_same(arch, monkeypatch):
    c, models, where, told = arch
    monkeypatch.setattr(archive, "copy_all", lambda: True)
    monkeypatch.setattr(archive, "_unlike", set())
    _mount(where)
    a = bytearray(b"m" * (5 << 20))
    _put(models / IN, bytes(a))
    for rel in (IN, LOOSE, "diffusion_models/P-H3/fasth3.safetensors"):  # where the model was before, twice
        _put(where / rel, bytes(a))
    stored = "loras/only_stored.safetensors"  # in no main: the one in a folder stays
    _put(where / stored)
    _put(where / "loras/Wan/only_stored.safetensors")
    a[len(a) // 2] = ord("x")
    _put(models / "vae" / "Wan" / "v.safetensors", bytes(a))
    a[len(a) // 2] = ord("y")
    _put(where / "vae" / "v.safetensors", bytes(a))  # the same name, size and ends: another file
    for _ in range(3):
        archive.work()
    left = {p.relative_to(where).as_posix() for p in where.rglob("*.safetensors")}
    assert left - {"vae/Wan/v.safetensors"} == {IN, "loras/Wan/only_stored.safetensors", "vae/v.safetensors"}  # (vae/Wan: copied from the main)
    assert set(archive.archived(c)) == left and not (where / "diffusion_models/P-H3").exists()


def test_a_restore_someone_waits_for_goes_before_the_backup_is_tidied(arch, monkeypatch):
    c, models, where, told = arch
    monkeypatch.setattr(archive, "copy_all", lambda: True)
    _mount(where)
    _put(models / IN)
    _put(where / LOOSE)
    _put(where / REL)
    archive.ask(c, [REL], archive.RESTORE)
    archive.work()
    assert (models / REL).exists() and (where / LOOSE).exists()
    archive.work()
    assert (where / IN).exists() and not (where / LOOSE).exists()
