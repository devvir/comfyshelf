"""Command line: python -m app {serve|scan|move|undo}

  serve            web gallery (default in Docker)
  scan             index new / moved / removed images
  move [--dry-run] sort indexed images into the sorted folder (needs a scan first)
  undo BATCH       put back the files of one move batch (batch ids are in the move log)
  reparse          re-read metadata from the graphs stored in the database (after parser updates)
  password --clear remove the page's password (forgotten): the page asks for a new one
  import ADDRESS   add another ComfyShelf to this one, by its page address (./shelf import ADDRESS): asks this
                   install's running page to do it, and asks the questions here
  canvas-check     turn each image's saved canvas into a job as ComfyShelf's canvas does, and compare with the
                   job ComfyUI's page made from it (saved in the image too): how faithful the canvas is
"""
import argparse
import os
import sys
from pathlib import Path

from . import config, db, extensions, prefs


def main(argv=None):
    ap = argparse.ArgumentParser(prog="comfyshelf", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd")
    sub.add_parser("serve")
    sub.add_parser("scan")
    m = sub.add_parser("move")
    m.add_argument("--dry-run", action="store_true")
    m.add_argument("--scan", action="store_true", help="scan first")
    u = sub.add_parser("undo")
    u.add_argument("batch")
    sub.add_parser("reparse")
    pw = sub.add_parser("password", help="remove the page's password (forgotten): the page asks for a new one")
    pw.add_argument("--clear", action="store_true")
    pw.add_argument("--set", action="store_true", help="root's new password, read from the input")
    sub.add_parser("protected", help="says whether root has a password: protected, or open")
    im = sub.add_parser("import", help="add another ComfyShelf to this one, by its page address")
    im.add_argument("address")
    im.add_argument("--only", help="only these kinds, comma separated (images,details,users,models...)")
    im.add_argument("--also", help="these kinds too, such as queue,trash")
    k = sub.add_parser("canvas-check")
    k.add_argument("--limit", type=int, default=0, help="only the newest N images")
    a = ap.parse_args(argv)
    s = config.load()
    db.init(s.db_path)
    from .reindex import migrate
    migrate()
    cmd = a.cmd or "serve"
    if cmd == "serve":
        import uvicorn
        # RELOAD=1 (development): starts again when a file under app/ or extensions/ changes
        reload = os.environ.get("RELOAD") == "1"
        # stopped (an update): the pages' event streams never end by themselves, and the server waited for them until
        # Docker killed it ten seconds later, answering nothing meanwhile. A second is enough for a request under way
        uvicorn.run("app.web:app", host=s.host, port=s.port, log_level="info", timeout_graceful_shutdown=1,
                    reload=reload, reload_dirs=[str(d) for d in (Path(__file__).parent, extensions.SHIPPED) if d.is_dir()] if reload else None)
    elif cmd == "import":
        from .importing import cli
        raise SystemExit(cli.run(s.port, a.address, a.only, a.also))
    elif cmd == "scan":
        from .scanner import scan
        scan(s.scan_dirs, prefs.now().library.scan.skip)
    elif cmd == "move":
        from .mover import move
        from .scanner import scan
        if a.scan:
            scan(s.scan_dirs, prefs.now().library.scan.skip)
        move(prefs.sorted_dir(s), s.move_dirs, prefs.now().library.scan.min_age, dry_run=a.dry_run)
    elif cmd == "password" and a.set:
        import sys
        from . import users
        try:
            c = db.connect()
            users.set_password(c, users.root(c), sys.stdin.readline().rstrip("\n"))
        except ValueError as e:
            sys.exit(str(e))
    elif cmd == "password":
        from .access import forget
        forget()
    elif cmd == "protected":
        from .access import protected
        print("protected" if protected() else "open")
    elif cmd == "reparse":
        from .reindex import reparse_all
        reparse_all()
    elif cmd == "undo":
        from .mover import undo
        undo(a.batch, [*s.move_dirs, prefs.sorted_dir(s)])
    elif cmd == "canvas-check":
        from .canvas_check import check
        return check(a.limit)
    return 0


if __name__ == "__main__":
    sys.exit(main())
