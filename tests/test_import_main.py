"""tools/import_main.py (temporary): aliases, names, notes, stars and scores from the main shelf's database."""
import sqlite3
import subprocess
import sys
from pathlib import Path

from app import db

ROOT = Path(__file__).resolve().parent.parent


def test_what_the_main_shelf_knows_comes_over(tmp_path, monkeypatch):
    main, here = tmp_path / "main", tmp_path / "next"
    (main / "data").mkdir(parents=True)
    (here / "data" / "shelf").mkdir(parents=True)
    (main / ".env").write_text("DATA_DIR=./data\n")
    saved = db._path, getattr(db._local, "conn", None)
    for p in (main / "data" / "comfyshelf.sqlite", here / "data" / "shelf" / "comfyshelf.sqlite"):
        db._local.conn = None
        db.init(p)
        db.connect().close()
    db._path, db._local.conn = saved
    m = sqlite3.connect(main / "data" / "comfyshelf.sqlite")
    m.executemany("INSERT INTO prompts (hash, text, alias) VALUES (?, ?, ?)", [("h1", "a park", "outdoors/park"), ("h2", "a room", None), ("h3", "x", "mine")])
    m.execute("INSERT INTO aliases VALUES ('model', 'juggernautXL_ragnarok', 'jugg')")
    m.executemany("INSERT INTO ratings VALUES (?, ?, ?)", [("s1", 5, 200.0), ("s2", 2, 50.0)])
    m.commit()
    n = sqlite3.connect(here / "data" / "shelf" / "comfyshelf.sqlite")
    n.executemany("INSERT INTO prompts (hash, text, alias) VALUES (?, ?, ?)", [("h1", "a park", None), ("h3", "x", "kept")])
    n.executemany("INSERT INTO ratings VALUES (?, ?, ?)", [("s2", 4, 100.0)])
    n.commit()
    (here / "shelf").write_text("")  # run from this shelf's folder
    tool = tmp_path / "next" / "tools"
    tool.mkdir()
    (tool / "import_main.py").write_text((ROOT / "tools/import_main.py").read_text())
    out = subprocess.run([sys.executable, str(tool / "import_main.py"), str(main)], capture_output=True, text=True, check=True, cwd=here).stdout
    assert "Done" in out
    rows = dict(n.execute("SELECT hash, alias FROM prompts").fetchall())
    assert rows == {"h1": "outdoors/park", "h3": "kept"}  # this shelf's own alias kept; unnamed ones not brought
    assert ("jugg",) in n.execute("SELECT alias FROM aliases").fetchall()
    assert dict(n.execute("SELECT sha256, stars FROM ratings").fetchall()) == {"s1": 5, "s2": 4}  # the newer stars
