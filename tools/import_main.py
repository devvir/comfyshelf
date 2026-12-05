"""Once only (temporary branch): what you gave the main shelf, brought into this one. Run on the machine, with
both shelves in their folders, from this shelf's folder:

    python3 tools/import_main.py /path/to/main/shelf [--dry-run]

or without this branch checked out:

    git fetch origin && git show origin/import-main:tools/import_main.py > /tmp/import_main.py
    python3 /tmp/import_main.py /path/to/main/shelf

Brings: prompt aliases (by prompt hash; this shelf's own aliases kept), model / LoRA / VAE / text encoder names,
notes, your stars (by file content; the newer kept), and the automatic scores (so they aren't computed again).
Nothing in the main shelf changes. Safe to run again."""
import argparse
import sqlite3
import sys
from pathlib import Path


def data_dir(shelf: Path, sub: str) -> Path:
    env = shelf / ".env"
    d = "./data"
    if env.exists():
        for line in env.read_text().splitlines():
            if line.startswith("DATA_DIR="):
                d = line.split("=", 1)[1].strip() or d
    p = Path(d)
    return (p if p.is_absolute() else shelf / p) / sub


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("main", type=Path, help="the main shelf's folder (its .env says where its data is)")
    ap.add_argument("--dry-run", action="store_true", help="count what would come, change nothing")
    a = ap.parse_args(argv)
    here = Path.cwd() if (Path.cwd() / "shelf").is_file() else Path(__file__).resolve().parent.parent  # this shelf: where you run it
    src = data_dir(a.main.resolve(), "comfyshelf.sqlite")
    dst = here / ".shelf/app/comfyshelf.sqlite"   # this shelf's (an older layout: data/shelf/)
    if not dst.is_file():
        dst = data_dir(here, "shelf/comfyshelf.sqlite")
    for p in (src, dst):
        if not p.is_file():
            sys.exit(f"No database at {p}")
    c = sqlite3.connect(dst, timeout=30)
    c.execute("ATTACH DATABASE ? AS main_shelf", (str(src),))
    steps = [
        ("prompts (with their aliases)", "INSERT OR IGNORE INTO prompts (hash, text, negative, alias, first_seen) "
         "SELECT hash, text, negative, alias, first_seen FROM main_shelf.prompts WHERE alias IS NOT NULL AND alias != ''"),
        ("prompt aliases", "UPDATE prompts SET alias = (SELECT m.alias FROM main_shelf.prompts m WHERE m.hash = prompts.hash) "
         "WHERE (alias IS NULL OR alias = '') AND hash IN (SELECT hash FROM main_shelf.prompts WHERE alias IS NOT NULL AND alias != '')"),
        ("model, LoRA, VAE, text encoder names", "INSERT OR IGNORE INTO aliases (kind, name, alias) SELECT kind, name, alias FROM main_shelf.aliases"),
        ("notes", "INSERT OR IGNORE INTO notes (kind, name, note) SELECT kind, name, note FROM main_shelf.notes"),
        ("stars", "INSERT INTO ratings (sha256, stars, at) SELECT sha256, stars, at FROM main_shelf.ratings WHERE true "
         "ON CONFLICT(sha256) DO UPDATE SET stars = excluded.stars, at = excluded.at WHERE coalesce(excluded.at, 0) > coalesce(ratings.at, 0)"),
        ("automatic scores", "INSERT OR IGNORE INTO scores SELECT * FROM main_shelf.scores"),
    ]
    try:
        for label, sql in steps:
            n = c.execute(sql).rowcount
            print(f"{label}: {n}")
        if a.dry_run:
            c.rollback()
            print("(dry run: nothing changed)")
        else:
            c.commit()
            print("Done: reload the page.")
    finally:
        c.close()


if __name__ == "__main__":
    main()
