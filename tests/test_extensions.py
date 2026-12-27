"""Extensions (app/extensions): found, run, switched, installed, and ComfyShelf without any."""
import ast
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
OURS = sorted(d for d in (ROOT / "extensions").iterdir() if (d / "manifest.json").is_file())


def _in_a_process(tmp_path, code: str) -> str:
    """Run apart from the other tests: a data folder and extensions of its own."""
    env = {**os.environ, "APP_DATA_DIR": str(tmp_path / "data"), "SCAN_DIRS": str(tmp_path / "images"), "SHELF_HOSTS": "testserver"}
    r = subprocess.run([sys.executable, "-c", code], cwd=ROOT, env=env, capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr[-3000:]
    return r.stdout


START = """
import sys
from pathlib import Path
from app import extensions
extensions.SHIPPED = Path({shipped!r})
from app import context, db
context.settings.data_dir.mkdir(parents=True, exist_ok=True)
from tests.samples import make_demo
make_demo(context.settings.scan_dirs[0])
db.init(context.settings.db_path)
from fastapi.testclient import TestClient
import app.web as web
"""


def _write(root: Path, id: str, server: str = "", **manifest) -> Path:
    d = root / id
    d.mkdir(parents=True)
    (d / "manifest.json").write_text(json.dumps({"id": id, "label": id.title(), "version": "1", "api": 1, **manifest}))
    if server:
        (d / "server.py").write_text(server)
    return d


def test_comfyshelf_without_any_extension_works(tmp_path):
    """What is core (notes/extensions.md): with nothing in extensions/, it starts, and every page's own lists answer."""
    (tmp_path / "none").mkdir()
    out = _in_a_process(tmp_path, START.format(shipped=str(tmp_path / "none")) + """
with TestClient(web.app) as c:
    c.post("/api/jobs/scan")
    import time
    for _ in range(600):
        if not c.get("/api/jobs").json()["running"]: break
        time.sleep(0.1)
    assert c.get("/api/extensions").json() == []
    assert not [r for r in web.app.routes if getattr(r, "path", "").startswith("/api/x/")]
    bad = {}
    for r in web.app.routes:
        path = getattr(r, "path", "")
        if "GET" in (getattr(r, "methods", None) or ()) and path.startswith("/api/") and "{" not in path and path not in ("/api/events", "/api/comfy/preview"):
            got = c.get(path)
            if got.status_code >= 500 and got.status_code not in (502, 503, 504):  # those: no engine here
                bad[path] = got.status_code
    assert not bad, bad
    one = c.get("/api/images", params={"limit": 1}).json()["items"][0]
    assert c.get(f"/api/images/{one['id']}").status_code == 200
    print("ok")
""")
    assert out.strip().endswith("ok")


def test_what_an_extension_adds_comes_and_goes_with_it(tmp_path):
    """Its routes, tables, listeners, workers and kinds of work: there while it is on, gone at once when it is not, its
    tables kept. One whose code fails, or made for another ComfyShelf, says so and leaves the rest alone."""
    x = tmp_path / "x"
    _write(x, "notes", """
from app.extension import APIRouter, database, events, may
from app.workers import Loop
from .words import HELLO

def first(c): c.execute("CREATE TABLE x_notes (id INTEGER PRIMARY KEY, text TEXT)")
def second(c): c.execute("ALTER TABLE x_notes ADD COLUMN at REAL")
MIGRATIONS = [first, second]
router = APIRouter(dependencies=[may.anyone])

@router.get("/all")
def every():
    return [r["text"] for r in database().execute("SELECT text FROM x_notes")]

@router.post("/add")
def add(text: str):
    database().execute("INSERT INTO x_notes (text, at) VALUES (?, 0)", (text + HELLO,))
    return {"ok": True}

@events.on("image.arrived")
def heard(e): pass

WORKERS = [Loop("notes", 60, lambda: None)]
ORDERS = {"note": object()}
""")
    (x / "notes" / "server").mkdir()
    (x / "notes" / "server.py").rename(x / "notes" / "server" / "__init__.py")  # its code as a folder
    (x / "notes" / "server" / "words.py").write_text("HELLO = '!'\n")
    _write(x, "broken", "raise RuntimeError('no good')")
    _write(x, "later", "raise RuntimeError('never run')", api=99)
    out = _in_a_process(tmp_path, START.format(shipped=str(x)) + """
from app import events, orders, workers
mine = lambda: [f for f in events._listeners["image.arrived"] if f.__name__ == "heard"]
with TestClient(web.app) as c:
    by = {e["id"]: e for e in c.get("/api/extensions").json()}
    assert by["notes"]["error"] is None and "no good" in by["broken"]["error"] and "another version" in by["later"]["error"], by
    assert c.post("/api/x/notes/add?text=hi").json() == {"ok": True} and c.get("/api/x/notes/all").json() == ["hi!"]
    names = lambda: [w["name"] for w in workers.status()]
    assert "notes" in names() and workers.get("notes").status()["alive"] and orders._kind("note") and mine()
    thread = workers.get("notes")._thread
    c.put("/api/extensions/notes", json={"enabled": False})
    assert c.get("/api/x/notes/all").status_code == 404 and "notes" not in names() and not thread.is_alive() and not mine()
    try: orders._kind("note"); raise SystemExit("still there")
    except ModuleNotFoundError: pass
    c.put("/api/extensions/notes", json={"enabled": True})  # again: what it kept is there, its tables made once
    assert c.get("/api/x/notes/all").json() == ["hi!"] and len(mine()) == 1 and workers.get("notes").status()["alive"]
    print("ok")
""")
    assert out.strip().endswith("ok")


def test_a_kind_of_file_an_extension_adds(tmp_path):
    """KINDS: files of its ending are the library's, of its kind, with what the kind reads from them and the picture it
    draws; the gallery's Type lists it, and it is taken from a device. Off: the kind is gone, at once."""
    x = tmp_path / "x"
    _write(x, "dots", """
import contextlib
from app.extension import Kind

def info(path):
    w, h = path.read_text().split()[:2]
    return {}, int(w), int(h)

@contextlib.contextmanager
def picture(path, at):
    from PIL import Image
    w, h = path.read_text().split()[:2]
    yield Image.new("RGB", (int(w), int(h)), "teal")

KINDS = [Kind("dots", "Dots", "dot file", (".dot",), info=info, picture=picture, load="LoadDots", load_input="dots")]
""")
    out = _in_a_process(tmp_path, START.format(shipped=str(x)) + """
import time
from app import kinds, scanner
from app.routes import applying
(context.settings.scan_dirs[0] / "one.dot").write_text("30 20 .")
def scanned(c):
    c.post("/api/jobs/scan")
    for _ in range(600):
        if not c.get("/api/jobs").json()["running"]: break
        time.sleep(0.1)
with TestClient(web.app) as c:
    assert kinds.get("dots").owner == "dots" and ".dot" in kinds.endings() and applying.LOADERS["dots"] == "LoadDots"
    scanned(c)
    got = c.get("/api/images", params={"kind": "dots"}).json()["items"]
    assert [(i["path"].rsplit("/", 1)[-1], i["width"], i["height"]) for i in got] == [("one.dot", 30, 20)], got
    assert all(not i["path"].endswith(".dot") for i in c.get("/api/images", params={"kind": "images"}).json()["items"])
    thumb = c.get(got[0]["thumb"])
    assert thumb.status_code == 200 and thumb.headers["content-type"].startswith("image/"), thumb.status_code
    assert c.get(f"/api/images/{got[0]['id']}").status_code == 200
    added = c.post("/api/images/add", params={"name": "two.dot"}, content=b"8 4 .")
    assert added.status_code == 200, added.text
    assert c.post("/api/images/add", params={"name": "notes.txt"}, content=b"x").status_code == 400
    c.put("/api/extensions/dots", json={"enabled": False})
    assert kinds.get("dots") is None and ".dot" not in kinds.endings() and "dots" not in applying.LOADERS
    assert c.get("/api/images", params={"kind": "dots"}).status_code == 400
    assert c.post("/api/images/add", params={"name": "three.dot"}, content=b"8 4 .").status_code == 400
    c.put("/api/extensions/dots", json={"enabled": True})
    assert c.get("/api/images", params={"kind": "dots"}).status_code == 200
    print("ok")
""")
    assert out.strip().endswith("ok")


def test_an_extension_builds_on_another(tmp_path):
    """requires: it runs only while the other does, and says which one it lacks and why. uses: it runs either way, and is
    given what the other offers while that one runs. Each is started after those it builds on, whatever their names."""
    x = tmp_path / "x"
    _write(x, "zbase", """
STARTED = []
class OFFERS:
    @staticmethod
    def greet(name): return f"hello {name}"
""")
    _write(x, "atop", """
from app.extension import APIRouter, may, others
assert others.get("zbase") is not None, "started before what it requires"
router = APIRouter(dependencies=[may.anyone])

@router.get("/greet")
def greet():
    extra = others.get("extra")
    return {"said": others.get("zbase").greet("you"), "extra": extra.more() if extra else None}
""", requires=["zbase"], uses=["extra", "zbase", 7])
    _write(x, "lonely", "", requires=["nowhere"])
    _write(x, "one", "", requires=["two"])
    _write(x, "two", "", uses=["one"])
    out = _in_a_process(tmp_path, START.format(shipped=str(x)) + """
import json
with TestClient(web.app) as c:
    by = lambda: {e["id"]: e for e in c.get("/api/extensions").json()}
    now = by()
    assert list(now).index("zbase") < list(now).index("atop")
    assert now["atop"]["error"] is None and now["atop"]["requires"] == ["zbase"] and now["atop"]["uses"] == ["extra"], now["atop"]
    assert c.get("/api/x/atop/greet").json() == {"said": "hello you", "extra": None}
    assert now["lonely"]["error"] == "It needs the extension nowhere, which is not installed."
    assert now["one"]["error"] == "It needs the extension Two, and Two needs it. One of the two must work without the other." and now["two"]["error"] is None
    c.put("/api/extensions/zbase", json={"enabled": False})
    now = by()
    assert now["atop"]["enabled"] and now["atop"]["error"] == "It needs the extension Zbase, which is switched off.", now["atop"]
    assert c.get("/api/x/atop/greet").status_code == 404
    c.put("/api/extensions/zbase", json={"enabled": True})
    assert by()["atop"]["error"] is None and c.get("/api/x/atop/greet").json()["said"] == "hello you"
    # what it only uses arrives: it is run again, and has it
    d = Path({shipped!r}) / "extra"
    d.mkdir()
    (d / "manifest.json").write_text(json.dumps({{"id": "extra", "label": "Extra", "version": "1", "api": 1}}))
    (d / "server.py").write_text("class OFFERS:\\n    more = staticmethod(lambda: 'more')\\n")
    from app import attributes
    attributes.reload() if hasattr(attributes, "reload") else None
    c.put("/api/extensions/extra", json={{"enabled": True}})
    assert c.get("/api/x/atop/greet").json() == {{"said": "hello you", "extra": "more"}}
    (d / "server.py").write_text("raise RuntimeError('broken')")
    c.put("/api/extensions/extra", json={{"enabled": True}})
    assert c.get("/api/x/atop/greet").json()["extra"] is None  # broken: done without
    print("ok")
""".replace("{shipped!r}", repr(str(x))).replace("{{", "{").replace("}}", "}"))
    assert out.strip().endswith("ok")


@pytest.mark.parametrize("d", OURS, ids=lambda d: d.name)
def test_ours_use_only_what_any_extension_may(d):
    """Our extensions are written as anybody's: of the app's code they import app.extension, and nothing else. (The
    page's half: web/src/extension/__tests__.)"""
    for f in [d / "server.py", *(d / "server").rglob("*.py")]:
        if not f.is_file():
            continue
        for n in ast.walk(ast.parse(f.read_text())):
            names = [a.name for a in n.names] if isinstance(n, ast.Import) else [n.module or ""] if isinstance(n, ast.ImportFrom) and not n.level else []
            wrong = [x for x in names if (x == "app" or x.startswith("app.")) and x != "app.extension"]
            assert not wrong, f"{f.relative_to(ROOT)}:{n.lineno} imports {wrong[0]}. Import it from app.extension, adding it there if it is missing."


@pytest.mark.parametrize("d", OURS, ids=lambda d: d.name)
def test_ours_name_the_extensions_they_build_on(d):
    """What one asks of another (others.get on the server, offered or useOffered on the page) is in its manifest, under
    requires or uses: that is what starts the other first, and says why when it is missing."""
    import re
    m = json.loads((d / "manifest.json").read_text())
    named = {*m.get("requires", []), *m.get("uses", [])}
    asked = set()
    for f in [d / "server.py", *(d / "server").rglob("*.py")]:
        if f.is_file():
            asked |= set(re.findall(r"others\.get\(\s*[\"']([a-z0-9_]+)[\"']", f.read_text()))
    for f in (d / "page").rglob("*.ts*") if (d / "page").is_dir() else []:
        asked |= set(re.findall(r"(?:useOffered|offered)(?:<[^>]*>)?\(\s*[\"']([a-z0-9_]+)[\"']", f.read_text()))
    asked.discard(d.name)  # (its own name, where it says how it is asked for)
    assert asked <= named, f"{d.name} asks for {sorted(asked - named)}, which its manifest does not name"
    assert named <= {x.name for x in OURS}, f"{d.name} builds on {sorted(named)}: not all of them are ours"


@pytest.mark.parametrize("d", OURS, ids=lambda d: d.name)
def test_ours_say_what_they_are(d):
    m = json.loads((d / "manifest.json").read_text())
    assert m["id"] == d.name and m["label"] and m["version"] and m["description"].endswith(".") and m["api"] == 1
    assert not (d / "page").is_dir() or (d / "page.js").is_file()


def test_ours_can_be_installed_from_a_zip_like_anybody_s(tmp_path):
    """Each of ours, taken out of the repository, packed and installed in a ComfyShelf that came with none, runs as it
    did: nothing of it lives outside its folder."""
    (tmp_path / "none").mkdir()
    out = _in_a_process(tmp_path, START.format(shipped=str(tmp_path / "none")) + f"""
import io, zipfile
def packed(d):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        for f in sorted(d.rglob("*")):
            if f.is_file() and "__pycache__" not in f.parts and f.relative_to(d).parts[0] not in ("page", "tests", "web", "service"):
                z.write(f, f"{{d.name}}-main/{{f.relative_to(d)}}")
    return b.getvalue()
ours = {[str(d) for d in OURS]!r}
with TestClient(web.app) as c:
    for d in map(Path, ours):
        r = c.post("/api/extensions/install", content=packed(d), headers={{"content-type": "application/zip"}})
        assert r.status_code == 200, (d.name, r.json())
    every = {{e["id"]: e for e in c.get("/api/extensions").json()}}
    assert set(every) == {{Path(d).name for d in ours}} and not any(e["error"] or e["shipped"] for e in every.values()), every
    for e in every.values():
        for address in [e["page"], *e["docs"]]:
            assert c.get(address).status_code == 200, address
    m = c.post("/api/x/movies/movies", json={{"title": "One"}}).json()
    assert c.get("/api/x/movies/movies").json()[0]["title"] == "One"
    assert c.delete("/api/extensions/movies").json() == {{"ok": True}} and c.get("/api/x/movies/movies").status_code == 404
    c.post("/api/extensions/install", content=packed(Path(next(d for d in ours if d.endswith("movies")))), headers={{"content-type": "application/zip"}})
    assert c.get(f"/api/x/movies/movies/{{m['id']}}").json()["title"] == "One"  # what it kept is there again
    print("ok")
""")
    assert out.strip().endswith("ok")
