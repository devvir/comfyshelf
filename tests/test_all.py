import json
import os
import time
from pathlib import Path

import pytest

from app import comfymeta, db, events, labels, mover, naming, scanner
from tests.samples import CHAR, graph, make_demo, write_png

FIX = Path(__file__).parent / "fixtures"


# ---------------------------------------------------------------- parser
def test_parse_comic_workflow_fixture():
    g = json.loads((FIX / "api_comic_panel_sdxl_cpu.json").read_text())
    m = comfymeta.parse_graph(g)
    assert m["model"] == "juggernautXL"
    assert [l["short"] for l in m["loras"]] == ["dmd2_sdxl_4step_lora_fp16"]
    assert (m["seed"], m["steps"], m["cfg"], m["sampler"], m["scheduler"]) == (123456, 8, 1.0, "lcm", "sgm_uniform")
    assert m["positive"].startswith("photo of a 35 year old man") and m["positive"].endswith("35mm photo")
    assert m["negative"] == "(ignored at CFG 1)"


def test_parse_inpaint_fixture():
    m = comfymeta.parse_graph(json.loads((FIX / "api_comic_scene_inpaint_sdxl_cpu.json").read_text()))
    assert m["model"] == "juggernautXL" and m["steps"] == 8


def test_sdxl_encoder_same_hash_as_basic():
    a = comfymeta.parse_graph(graph(scene="x"))
    b = comfymeta.parse_graph(graph(scene="x", sdxl_encoder=True))
    c = comfymeta.parse_graph(graph(scene="x", concat=False))
    assert a["prompt_hash"] == b["prompt_hash"] == c["prompt_hash"]
    assert comfymeta.parse_graph(graph(scene="y"))["prompt_hash"] != a["prompt_hash"]


def test_sdxl_encoder_different_g_l():
    g = graph()
    g["14"]["inputs"].pop("text")
    g["14"] = {"class_type": "CLIPTextEncodeSDXL", "inputs": {"clip": ["1", 1], "text_g": "a man", "text_l": "film grain"}}
    m = comfymeta.parse_graph(g)
    assert m["positive_g"] == "a man" and m["positive_l"] == "film grain"
    assert "g: a man" in m["positive"]


def test_advanced_sampler_and_seed_node_and_no_lora():
    m = comfymeta.parse_graph(graph(loras=(), advanced=True, seed_node=True, seed=42))
    assert m["seed"] == 42 and m["loras"] == []


def test_lora_order_upstream_first():
    m = comfymeta.parse_graph(graph(loras=("a.safetensors", "sub/b.safetensors")))
    assert [l["short"] for l in m["loras"]] == ["a", "b"]


def test_whitespace_does_not_change_hash():
    a = comfymeta.parse_graph(graph(scene="in a  cafe"))["prompt_hash"]
    b = comfymeta.parse_graph(graph(scene="in a cafe "))["prompt_hash"]
    assert a == b


def test_encoder_with_prompt_and_negative_in_one_node():  # Qwen Image, Mage: outputs 0 and 1 are positive and negative
    recipe = json.loads((Path(__file__).parent.parent / "app/recipes/qwen_image2/txt2img.json").read_text())
    g = recipe.get("prompt", recipe) if isinstance(recipe.get("prompt"), dict) else recipe
    g["2"]["inputs"].update(prompt="a cat", negative_prompt="blur")
    m = comfymeta.parse_graph(g)
    assert (m["positive"], m["negative"]) == ("a cat", "blur")


def test_no_sampler():
    with pytest.raises(comfymeta.ParseError):
        comfymeta.parse_graph({"1": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": "x"}}})


# ---------------------------------------------------------------- naming
def test_names():
    row = {"model": "juggernautXL", "loras_json": json.dumps([{"short": "dmd2_sdxl_4step_lora_fp16"}]),
           "prompt_hash": "abcd1234" + "0" * 56, "steps": 8, "seed": 1234, "cfg": 1.3, "sampler": "lcm", "scheduler": "exponential"}
    al = {("lora", "dmd2_sdxl_4step_lora_fp16"): "dmd2"}
    assert naming.model_folder(row, al) == "juggernautXL|dmd2"
    assert naming.base_name(row) == "abcd1234|S=8|Z=1234|CFG=1.3|lcm|exponential"
    assert naming.prompt_folder(row, {}) == "abcd1234"
    assert naming.prompt_folder(row, {row["prompt_hash"]: "cafe-test"}) == "cafe-test"
    assert naming.fmt_num(1.0) == "1"
    assert naming.safe("a/b") == "a_b"


# ---------------------------------------------------------------- scan + move
@pytest.fixture
def lib(tmp_path):
    root = tmp_path / "images"
    make_demo(root)
    db._local.__dict__.clear()
    db.init(tmp_path / "t.sqlite")
    old = time.time() - 3600
    for p in root.rglob("*.png"):
        os.utime(p, (old, old))
    return root


def test_scan_then_rescan_is_incremental(lib):
    s1 = scanner.scan([lib], [], log=lambda *_: None)
    assert s1["new"] == s1["files"] == 29 and s1["errors"] == 0  # the PNG without metadata is not one
    s2 = scanner.scan([lib], [], log=lambda *_: None)
    assert s2["unchanged"] == 29 and s2["new"] == 0


def test_a_file_that_cannot_be_taken_does_not_stop_the_others_nor_their_news(lib, monkeypatch):
    """A video still being written made the reader fail in a way the scan did not expect: the whole look stopped, and
    the news of what it had recorded was never said (the gallery waited for a reload)."""
    from app import arrival, events
    real, said = arrival.new_image, []
    monkeypatch.setattr(events, "emit", lambda name, profile=None, /, **d: said.append(name))
    odd = lambda c, path, *a, **k: (_ for _ in ()).throw(AttributeError("no width")) if path.name == "ComfyUI_00001_.png" else real(c, path, *a, **k)  # noqa: E731
    monkeypatch.setattr(arrival, "new_image", odd)
    s = scanner.scan([lib], [], log=lambda *_: None, quick=True)
    assert s["new"] == s["files"] - 1 and s["errors"] == 1  # that one: the PNG without metadata is not an error
    assert said.count("image.arrived") == s["new"]


def test_a_video_still_being_written_is_left_for_the_next_look(lib):
    from tests.samples import write_mp4
    v = write_mp4(lib / "writing.mp4", {"1": {"class_type": "X", "inputs": {}}})
    os.utime(v, None)  # written just now
    assert scanner.scan([lib], [], log=lambda *_: None, quick=True)["new"] == 29  # the pictures; the video changed just now
    old = time.time() - 60
    os.utime(v, (old, old))
    assert scanner.scan([lib], [], log=lambda *_: None, quick=True)["new"] == 1
    # taken, it was made to start at once (quickstart.py): the same video, the prompt it was made with still read from it
    from app import quickstart
    c = db.connect()
    r = c.execute("SELECT graph_json, size FROM images WHERE path = ?", (str(v),)).fetchone()
    assert quickstart.ready(v) and '"class_type": "X"' in r["graph_json"] and r["size"] == v.stat().st_size
    assert scanner.scan([lib], [], log=lambda *_: None, quick=True)["new"] == 0  # and it is not a new file at the next look


def test_a_video_is_its_jobs_own_until_the_job_has_ended(lib):
    """A job can leave its video untouched for longer than a moment and come back to it (a long step between two
    writes): filed meanwhile, the engine found its file gone. While the job runs, its video stays where it is."""
    from tests.samples import write_mp4
    c = db.connect()
    c.execute("INSERT INTO queue (id, position, state, graph, created_at) VALUES ('abcdef12-0000-4000-8000-000000000001', 1, 'running', '{}', ?)", (time.time(),))
    c.commit()
    mine = write_mp4(lib / "cs-6~abcdef12_00001_.mp4", {"1": {"class_type": "X", "inputs": {}}})
    other = write_mp4(lib / "cs-6~0123abcd_00001_.mp4", {"1": {"class_type": "Y", "inputs": {}}})  # a job that is not running: nobody's any more
    old = time.time() - 60
    os.utime(mine, (old, old)); os.utime(other, (old, old))
    assert scanner.scan([lib], [], log=lambda *_: None, quick=True)["new"] == 30  # the pictures and the other video
    assert not c.execute("SELECT 1 FROM images WHERE path = ?", (str(mine),)).fetchone()
    c.execute("UPDATE queue SET state = 'done' WHERE id LIKE 'abcdef12%'")
    c.commit()
    assert scanner.scan([lib], [], log=lambda *_: None, quick=True)["new"] == 1


def test_scan_detects_moved_file_by_hash(lib):
    scanner.scan([lib], [], log=lambda *_: None)
    src = lib / "ComfyUI_00001_.png"
    (lib / "elsewhere").mkdir()
    src.rename(lib / "elsewhere" / "renamed.png")
    s = scanner.scan([lib], [], log=lambda *_: None)
    assert s["moved"] == 1 and s["new"] == 0
    c = db.connect()
    assert c.execute("SELECT COUNT(*) FROM images WHERE path LIKE '%renamed.png'").fetchone()[0] == 1


def test_scan_marks_missing(lib):
    scanner.scan([lib], [], log=lambda *_: None)
    (lib / "ComfyUI_00002_.png").unlink()
    s = scanner.scan([lib], [], log=lambda *_: None)
    assert s["missing"] == 1


def test_the_staging_folder_is_watched_and_filed(lib):
    """The engine writes to output/.staging; the watch (every second) indexes what lands there and files it into
    output/images/<collection>/. Hidden folders are otherwise left alone (.trash), and the full scan finds files gone."""
    from app import mover
    from app.config import STAGING
    from tests.samples import graph
    staging = lib / STAGING
    staging.mkdir()
    fresh = write_png(staging / "ComfyUI_00099_.png", graph(seed=4242), color=(1, 2, 3))
    old = time.time() - 60
    os.utime(fresh, (old, old))
    s = scanner.scan([staging], [], log=lambda *_: None, quick=True)
    assert s["new"] == 1 and s["missing"] == 0
    m = mover.move(lib, [lib], 0, log=lambda *_: None)
    assert m["moved"] == 1 and not fresh.exists() and list((lib / ":root:" / "images").rglob("*.png"))  # filed, out of staging, in root's space
    scanner.scan([lib], [], log=lambda *_: None)
    gone = next((lib / ":root:" / "images").rglob("*.png"))
    gone.unlink()
    assert scanner.scan([lib], [], log=lambda *_: None)["missing"] == 1


def test_move_files_by_collection_and_hash_and_is_idempotent(lib):
    """output/:root:/images/<collection>/<hash>.png (root's own space): the collection its own or its prompt's
    ("default" without), the name its content's hash; the model, LoRAs and settings no longer in paths."""
    scanner.scan([lib], [], log=lambda *_: None)
    root = lib / ":root:"
    dry = mover.move(lib, [lib], 0, dry_run=True, log=lambda *_: None)
    assert dry["planned"] == 28 and not (root / "images").exists()
    res = mover.move(lib, [lib], 0, log=lambda *_: None)
    assert res["moved"] == 28 and res["failed"] == 0
    c = db.connect()
    for r in c.execute("SELECT path, sha256 FROM images WHERE has_meta=1"):
        p = Path(r["path"])
        assert p.exists() and p.parent == root / "images" / "default" and p.name == r["sha256"][:16] + ".png"
    # nothing left to do, and a scan finds everything where the db says
    assert mover.move(lib, [lib], 0, log=lambda *_: None)["planned"] == 0
    s = scanner.scan([lib], [], log=lambda *_: None)
    assert s["unchanged"] == 29 and s["moved"] == 0
    assert (lib / "not_from_comfy.png").exists()  # the file without metadata stays put
    assert not (lib / "experiments").exists() and lib.is_dir()  # the folder emptied by the move is gone


def test_collections_are_folders_and_images_can_have_their_own(lib):
    from app import labels
    scanner.scan([lib], [], log=lambda *_: None)
    c = db.connect()
    h = c.execute("SELECT prompt_hash FROM images WHERE positive LIKE '%old town%' LIMIT 1").fetchone()[0]
    labels.set_prompts(c, [h], "outdoors/old town", ["outdoors", "town"])
    one = c.execute("SELECT id, sha256 FROM images WHERE prompt_hash=? LIMIT 1", (h,)).fetchone()
    labels.set_images(c, [one["sha256"]], "favourites", ...)
    c.commit()
    mover.move(lib, [lib], 0, log=lambda *_: None)
    home = lib / ":root:"  # root's own space
    town = list((home / "images/outdoors/old town").glob("*.png"))
    assert town and all(p.stem in {r[0][:16] for r in c.execute("SELECT sha256 FROM images WHERE prompt_hash=?", (h,))} for p in town)
    assert (home / "images/favourites" / (one["sha256"][:16] + ".png")).exists()   # its own collection
    labels.set_images(c, [one["sha256"]], inherit=("collection",))                 # back to its prompt's
    c.commit()
    assert mover.move(lib, [lib], 0, log=lambda *_: None)["planned"] == 0          # filed images aren't looked at again
    mover.move(lib, [lib], 0, log=lambda *_: None, ids=[one["id"]])                 # those whose collection changed are
    assert (home / "images/outdoors/old town" / (one["sha256"][:16] + ".png")).exists() and not (home / "images/favourites").exists()


def test_a_second_copy_of_an_image_goes_to_the_trash(lib):
    import shutil
    scanner.scan([lib], [], log=lambda *_: None)
    c = db.connect()
    src = Path(c.execute("SELECT path FROM images WHERE has_meta=1 LIMIT 1").fetchone()[0])
    shutil.copy(src, lib / "copy.png")
    scanner.scan([lib], [], log=lambda *_: None)
    res = mover.move(lib, [lib], 0, log=lambda *_: None)
    assert res["failed"] == 0 and len(list((lib / ".trash/duplicates").glob("*copy.png"))) + len(list((lib / ".trash/duplicates").glob("*.png"))) >= 1
    assert len({p.name for p in (lib / ":root:" / "images").rglob("*.png")}) == 28  # one of each


def test_remove_emptied_never_forces(tmp_path):
    root = tmp_path / "images"
    (root / "a" / "b").mkdir(parents=True)
    (root / "busy" / "c").mkdir(parents=True)
    (root / "busy" / "new.png").write_bytes(b"x")  # written just after the move
    n = mover.remove_emptied({root / "a" / "b", root / "busy" / "c", tmp_path / "outside"}, [root])
    assert n == 3 and not (root / "a").exists()
    assert (root / "busy" / "new.png").exists()  # not empty: kept, and the walk up stops there
    assert root.is_dir()
    (tmp_path / "outside").mkdir()
    assert mover.remove_emptied({tmp_path / "outside", root}, [root]) == 0  # outside the roots, or a root: kept


def test_min_age_protects_fresh_files(lib):
    scanner.scan([lib], [], log=lambda *_: None)
    c = db.connect()
    c.execute("UPDATE images SET made_at=?", (time.time(),))
    c.commit()
    assert mover.move(lib / "sorted", [lib], 120, dry_run=True, log=lambda *_: None)["planned"] == 0


def _legacy(path):
    """A database as the first versions made it: no AUTOINCREMENT, no gen_sig, family, kind or batch, aliases
    limited to models and LoRAs, an index since replaced, no user_version."""
    import re
    import sqlite3
    sql = db.SCHEMA.replace(" AUTOINCREMENT", "")
    sql = re.sub(r"(graph_json  TEXT),(.*\n)  gen_sig .*\n  family .*\n  profile .*\n  gen_w .*\n  gen_h .*\n  job .*\n  kind        TEXT NOT NULL DEFAULT 'images'.*\n", r"\1\2", sql)
    sql = re.sub(r"(error       TEXT),\n  profile .*\n  user .*\n  engine .*\n  pin .*\n  skips .*\n  why .*\n  retried .*\n  care .*\n  inputs .*\n  lane .*\n  --.*\n  summary .*\n  job_sig .*\n  k_model .*\n  as_image .*\n", r"\1\n", sql)  # the queue before spaces and engines
    sql = re.sub(r"CREATE INDEX IF NOT EXISTS ix_queue_(lane|unread|key|line|sig) .*\n", "", sql)  # its lanes and summaries came later
    sql = sql[:sql.index("CREATE TABLE IF NOT EXISTS users (")]  # no users or spaces yet
    sql = re.sub(r"(error      TEXT),\n  kind .*\n  batch .*\n  labels .*\n  profile .*\n", r"\1\n", sql)
    a, b = sql.index("CREATE TABLE IF NOT EXISTS prompts ("), sql.index("CREATE TABLE IF NOT EXISTS aliases (")  # prompts before spaces and tags
    sql = sql[:a] + ("CREATE TABLE IF NOT EXISTS prompts (\n  hash TEXT PRIMARY KEY,\n  text TEXT,\n  negative TEXT,\n  alias TEXT,\n  first_seen REAL\n);\n"
                     "CREATE INDEX IF NOT EXISTS ix_prompts_alias ON prompts(alias);\n\n") + sql[b:]
    sql = re.sub(r"  trashed .*\n  origin .*\n", "", sql)
    sql = re.sub(r"  owner       TEXT,.*\n", "", sql)  # pictures of an extension's own came much later
    sql = "\n".join(l for l in sql.split("\n") if "images_owner" not in l)
    sql = "\n".join(l for l in sql.split("\n") if "ix_images_sig" not in l and "(batch)" not in l and "ix_images_profile" not in l and "ix_images_model_family" not in l and "ix_images_job" not in l and "ix_images_kind" not in l)
    sql = sql.replace("kind  TEXT NOT NULL,                 -- model | lora", "kind  TEXT NOT NULL CHECK (kind IN ('model','lora')), -- model | lora")
    old = sqlite3.connect(path)
    old.executescript(sql + "CREATE INDEX ix_images_model ON images(model);")
    assert "gen_sig" not in {r[1] for r in old.execute("PRAGMA table_info(images)")}
    return old


def _shape(path):
    import sqlite3
    c = sqlite3.connect(path)
    out = {}
    for kind, name, tbl in c.execute("SELECT type, name, tbl_name FROM sqlite_master WHERE name NOT LIKE 'sqlite_%' AND type IN ('table', 'index')"):
        info = "table_info" if kind == "table" else "index_xinfo"
        out[(kind, name, tbl)] = [tuple(r) for r in c.execute(f"PRAGMA {info}({name})")]
    out["version"] = c.execute("PRAGMA user_version").fetchone()[0]
    return out


def test_migrated_database_is_a_new_one(tmp_path):
    _legacy(tmp_path / "old.sqlite").close()
    for p in ("old.sqlite", "new.sqlite"):
        db._local.__dict__.clear()
        db.init(tmp_path / p)
        db.connect().close()
    db._local.__dict__.clear()
    assert _shape(tmp_path / "old.sqlite") == _shape(tmp_path / "new.sqlite")


def test_the_first_releases_database_upgrades(tmp_path):
    """A database exactly as the first release made it (tests/fixtures/databases), with a named prompt: it ends up
    in today's shape, its name kept, and a copy of the old file stays beside it."""
    import sqlite3
    old = sqlite3.connect(tmp_path / "old.sqlite")
    old.executescript((Path(__file__).parent / "fixtures" / "databases" / "v0-first-release.sql").read_text())
    old.execute("INSERT INTO images(id, sha256, size, mtime_ns, path, prompt_hash) VALUES (1, 's1', 1, 1, '/x/1.png', 'h1')")
    old.execute("INSERT INTO prompts(hash, text, alias) VALUES ('h1', 'a cat', 'cats')")
    old.commit(); old.close()
    for p in ("old.sqlite", "new.sqlite"):
        db._local.__dict__.clear()
        db.init(tmp_path / p)
        db.connect().close()
    db._local.__dict__.clear()
    assert _shape(tmp_path / "old.sqlite") == _shape(tmp_path / "new.sqlite")
    db.init(tmp_path / "old.sqlite")
    assert db.connect().execute("SELECT value FROM attribute_values WHERE attr = 'collection' AND target = 'h1'").fetchone()[0] == "cats"
    copies = list(tmp_path.glob("old.sqlite.before-0-*"))
    assert len(copies) == 1 and sqlite3.connect(copies[0]).execute("SELECT alias FROM prompts").fetchone()[0] == "cats"
    assert not list(tmp_path.glob("new.sqlite.before-*"))  # nothing to keep of a new one
    db.connect().close(); db._local.__dict__.clear()


def test_a_failed_upgrade_changes_nothing_and_a_newer_database_is_refused(tmp_path, monkeypatch):
    path = tmp_path / "old.sqlite"
    _legacy(path).close()

    def broken(c):
        c.execute("CREATE TABLE half_done (x)")
        raise RuntimeError("stopped halfway")
    from app import migrations
    first = migrations.steps()[:3]
    monkeypatch.setattr(migrations, "steps", lambda: [*first, broken])
    db._local.__dict__.clear()
    with pytest.raises(RuntimeError, match="halfway"):
        db.init(path)
    c = db.connect()
    assert c.execute("PRAGMA user_version").fetchone()[0] == 3  # the steps before it stay done
    assert c.execute("SELECT 1 FROM sqlite_master WHERE name = 'half_done'").fetchone() is None
    c.execute("PRAGMA user_version = 99"); c.commit(); c.close()
    db._local.__dict__.clear()
    with pytest.raises(db.NewerDatabase):
        db.init(path)
    db.connect().close(); db._local.__dict__.clear()


def test_old_database_stops_reusing_ids(tmp_path):
    path = tmp_path / "old.sqlite"
    old = _legacy(path)
    for i in (1, 2, 3):
        old.execute("INSERT INTO images(id, sha256, size, mtime_ns, path) VALUES (?, ?, 1, 1, ?)", (i, f"s{i}", f"/x/{i}.png"))
    old.execute("INSERT INTO moves(image_id) VALUES (7)")  # an id that was in use once
    old.commit(); old.close()
    db._local.__dict__.clear()
    db.init(path)
    c = db.connect()
    assert [r[0] for r in c.execute("SELECT id FROM images ORDER BY id")] == [1, 2, 3]
    c.execute("INSERT INTO images(sha256, size, mtime_ns, path) VALUES ('s9', 1, 1, '/x/9.png')")
    assert c.execute("SELECT max(id) FROM images").fetchone()[0] == 8


def test_undo(lib):
    scanner.scan([lib], [], log=lambda *_: None)
    res = mover.move(lib / "sorted", [lib], 0, log=lambda *_: None)
    u = mover.undo(res["batch"], [lib, lib / "sorted"], log=lambda *_: None)
    assert u["restored"] == 28
    assert (lib / "ComfyUI_00001_.png").exists() and (lib / "experiments").is_dir()
    assert not any((lib / "sorted").iterdir())  # the folders the move made are gone again


# ---------------------------------------------------------------- v2: negative in the hash, alias groups, migration
def test_negative_is_part_of_hash():
    a = comfymeta.parse_graph(graph(scene="x", negative="blurry"))["prompt_hash"]
    b = comfymeta.parse_graph(graph(scene="x", negative="cartoon"))["prompt_hash"]
    assert a != b
    # an empty negative hashes like the positive prompt alone
    assert comfymeta.parse_graph(graph(scene="x", negative=""))["prompt_hash"] == comfymeta.prompt_hash({"text": CHAR + ", x"})


def test_several_prompts_share_an_alias_folder(lib):
    scanner.scan([lib], [], log=lambda *_: None)
    c = db.connect()
    hashes = [r[0] for r in c.execute("SELECT hash FROM prompts")]
    assert len(hashes) == 2
    labels.name_prompts(c, c.execute("SELECT profile FROM prompts").fetchone()[0], hashes, "man-variants")
    c.commit()
    mover.move(lib, [lib], 0, log=lambda *_: None)
    folder = lib / ":root:" / "images" / "man-variants"
    shas = {r[0][:16] for r in c.execute("SELECT sha256 FROM images WHERE has_meta=1")}
    assert {p.stem for p in folder.iterdir()} == shas  # both prompts' images in one folder


def test_migration_from_positive_only_hash(lib):
    from app import reindex
    scanner.scan([lib], [], log=lambda *_: None)
    c = db.connect()
    real = c.execute("SELECT prompt_hash FROM images WHERE positive LIKE '%old town%' LIMIT 1").fetchone()[0]
    # pretend this database was written by version 1, with an alias on the old hash
    c.execute("UPDATE images SET prompt_hash='old' || substr(prompt_hash, 4) WHERE prompt_hash=?", (real,))
    c.execute("UPDATE prompts SET hash='old' || substr(hash, 4) WHERE hash=?", (real,))
    P = c.execute("SELECT profile FROM images LIMIT 1").fetchone()[0]
    labels.name_prompts(c, P, ["old" + real[3:]], "walk")
    db.set_setting(c, "hash_version", 1)
    c.commit()
    reindex.migrate(log=lambda *_: None)
    assert c.execute("SELECT COUNT(*) FROM images WHERE prompt_hash LIKE 'old%'").fetchone()[0] == 0
    assert labels.prompt_collection(c, P, real) == "walk"
    assert labels.prompt_collection(c, P, "old" + real[3:]) is None  # what the old hash was given went with it
    assert c.execute("SELECT COUNT(*) FROM prompts WHERE hash LIKE 'old%'").fetchone()[0] == 0
    assert db.get_setting(c, "hash_version") == str(comfymeta.HASH_VERSION)


def test_images_folder_moved(lib, tmp_path):
    from app import reindex
    scanner.scan([lib], [], log=lambda *_: None)
    reindex.relocate(lib, log=lambda *_: None)  # remembers where the images are
    new = tmp_path / "comfyui" / "output"
    new.parent.mkdir(parents=True)
    lib.rename(new)
    assert reindex.relocate(new, log=lambda *_: None) == 29
    c = db.connect()
    assert all(r[0].startswith(str(new)) for r in c.execute("SELECT path FROM images"))
    assert scanner.scan([new], [], log=lambda *_: None)["unchanged"] == 29


def test_a_scan_makes_no_thumbnails_the_background_pass_and_the_first_request_do(lib, tmp_path):
    from app import thumbs
    tdir = tmp_path / "thumbs"
    s = scanner.scan([lib], [], log=lambda *_: None)
    events.drain()  # (the listeners are told a moment after the scan: all of it heard before what they left is cleared)
    thumbs._wanted.clear()  # what arrived before (this scan's images, where the app's listeners are loaded): the walk's, not this test's
    c = db.connect()
    rows = c.execute("SELECT sha256, path FROM images").fetchall()
    shas = [r[0] for r in rows]
    assert s["new"] and not any(thumbs.path_of(tdir, h).exists() for h in shas)  # recorded, not drawn
    assert thumbs.make(tdir, Path(rows[0]["path"]), shas[0]).exists()  # asked for (the page): made then, once
    newest = c.execute("SELECT id, sha256 FROM images ORDER BY id DESC LIMIT 2").fetchall()
    for r in newest:  # two images arrived (listeners/thumbnails.py): the worker's next round makes theirs
        thumbs.want(r["id"])
    thumbs.want(987654)  # one that is gone by then: passed over
    assert thumbs.arrivals(tdir) == 3 and all(thumbs.path_of(tdir, r["sha256"]).exists() for r in newest) and thumbs.arrivals(tdir) == 0
    for r in newest:
        thumbs.path_of(tdir, r["sha256"]).unlink()
    n = 0
    while db.get_setting(c, "thumbs_before") != "0":  # the pass after a full scan: every other one
        n += thumbs.backfill(tdir, batch=2)
    assert n == len(shas) - 1 and all(thumbs.path_of(tdir, h).exists() for h in shas)
    assert thumbs.backfill(tdir) == 0  # done: nothing more
    thumbs.path_of(tdir, shas[1]).unlink()
    scanner.scan([lib], [], log=lambda *_: None)  # a full rescan: the pass walks again
    while db.get_setting(c, "thumbs_before") != "0":
        n += thumbs.backfill(tdir, batch=2)
    assert thumbs.path_of(tdir, shas[1]).exists()


def test_a_piece_of_work_is_kept_whole_or_undone(tmp_path):
    """db.owned (every route, listener and worker round): what failed work wrote is gone, and nothing is left open."""
    db._local.__dict__.clear()
    db.init(tmp_path / "t.sqlite")
    c = db.connect()

    @db.owned
    def work(fail):
        c.execute("INSERT INTO settings(key, value) VALUES ('owned', ?)", (str(fail),))
        if fail:
            raise ValueError("no")
    with pytest.raises(ValueError):
        work(True)
    assert not c.in_transaction and db.get_setting(c, "owned") is None
    work(False)
    assert not c.in_transaction and db.get_setting(c, "owned") == "False"
    c.close(); db._local.__dict__.clear()


def test_folders_in_the_staging_folder_stay_once_emptied(tmp_path):
    """The engine makes its folder in .staging, then writes into it: a folder removed in between failed short jobs
    with "No such file or directory"."""
    root = tmp_path / "out"
    space = root / ".staging" / ":root:"
    space.mkdir(parents=True)
    (root / "x").mkdir()
    assert mover.remove_emptied({space, root / "x"}, [root]) == 1
    assert space.is_dir() and not (root / "x").exists()
