"""The Manager (app/manager.py): the engine's config files, applying changes, catalogues (made up here, in the
shape of ComfyUI-Manager's lists), git's ref advertisement, model downloads (from a server on this machine)."""
import json
from pathlib import Path
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from app import manager

SHA1, SHA2 = "a" * 40, "b" * 40


@pytest.fixture
def cfg(tmp_path, monkeypatch):
    d = tmp_path / "engine"
    d.mkdir()
    (d / "comfyui.txt").write_text("# the release\nv0.47.2\n")
    (d / "packs.txt").write_text(f"# The packs\n# more words\n\n# FaceDetailer\nhttps://github.com/x/Impact {SHA1}\n# its detectors\nhttps://github.com/x/Sub {SHA2}\n")
    monkeypatch.setenv("ENGINE_CONFIG", str(d))
    cache = tmp_path / "cache"
    cache.mkdir()
    monkeypatch.setattr(manager, "_cache_dir", lambda: cache)
    monkeypatch.setattr(manager, "_models_root", lambda: tmp_path / "models")
    manager._lists.clear()
    yield d
    manager.downloads.clear()


def test_packs_read_and_written_back_with_their_comments(cfg):
    head, packs = manager.read_packs()
    assert head == ["# The packs", "# more words", ""]
    assert [(p.url, p.commit, p.notes, p.dir) for p in packs] == [
        ("https://github.com/x/Impact", SHA1, ["# FaceDetailer"], "Impact"), ("https://github.com/x/Sub", SHA2, ["# its detectors"], "Sub")]
    before = (cfg / "packs.txt").read_text()
    manager.write_packs(head, packs)
    assert (cfg / "packs.txt").read_text() == before


def test_what_applying_would_change(cfg):
    assert manager.pending()["known"] is False
    (cfg / "built").mkdir()
    for f in ("comfyui.txt", "packs.txt"):
        (cfg / "built" / f).write_text((cfg / f).read_text())
    assert manager.pending() == {"known": True, "comfyui": None, "added": [], "removed": [], "changed": []}
    manager.add_pack("https://github.com/y/Math.git/", commit=SHA2, note="maths")
    manager.remove_pack("https://github.com/x/sub")  # the same repository, however written
    manager.write_version("v0.48.0")
    assert manager.pending() == {"known": True, "comfyui": ["v0.47.2", "v0.48.0"], "added": ["https://github.com/y/Math"],
                                 "removed": ["https://github.com/x/Sub"], "changed": []}
    assert "# maths\nhttps://github.com/y/Math " + SHA2 in (cfg / "packs.txt").read_text()
    assert (cfg / "comfyui.txt").read_text() == "# the release\nv0.48.0\n"
    with pytest.raises(manager.ManagerError, match="already"):
        manager.add_pack("https://github.com/Y/math", commit=SHA1)
    with pytest.raises(manager.ManagerError, match="not in"):
        manager.remove_pack("https://github.com/nobody/none")


def pkt(s: str) -> bytes:
    return f"{len(s) + 4:04x}{s}".encode()


def test_the_head_commit_from_gits_ref_advertisement():
    body = pkt("# service=git-upload-pack\n") + b"0000" + pkt(f"{SHA2} HEAD\0multi_ack symref=HEAD:refs/heads/main\n") + pkt(f"{SHA2} refs/heads/main\n") + b"0000"
    assert manager.head_of(body) == SHA2
    assert manager.head_of(b"0000") is None
    with pytest.raises(manager.ManagerError, match="is not a git address"):
        manager.head_commit("ftp://example.com/x")


def test_catalogues_search_and_missing_nodes(cfg):
    cache = manager._cache_dir()
    (cache / "custom-node-list.json").write_text(json.dumps({"custom_nodes": [
        {"title": "Impact Pack", "author": "Dr.Lt.Data", "reference": "https://github.com/x/Impact", "files": ["https://github.com/x/Impact"],
         "install_type": "git-clone", "description": "Detailers <b>and</b> more"},
        {"title": "Math Nodes", "author": "someone", "reference": "https://github.com/y/Math", "files": ["https://github.com/y/Math.git"],
         "install_type": "git-clone", "description": "Arithmetic"},
        {"title": "A script", "author": "z", "reference": "https://example.com/a.py", "files": ["https://example.com/a.py"], "install_type": "copy"}]}))
    (cache / "extension-node-map.json").write_text(json.dumps({
        "https://github.com/fork/Bundle": [["FaceDetailer"], {"title_aux": "A bundle"}],
        "https://github.com/x/Impact": [["FaceDetailer", "SAMLoader"], {"title_aux": "Impact"}],
        "https://github.com/y/Math": [["CM_Add"], {"title_aux": "Math", "nodename_pattern": "^CM_"}]}))
    (cache / "github-stats.json").write_text(json.dumps({"https://github.com/x/Impact": {"stars": 3000}, "https://github.com/fork/Bundle": {"stars": 4}}))
    (cache / "model-list.json").write_text(json.dumps({"models": [
        {"name": "4x UltraSharp", "type": "upscale", "base": "upscale", "save_path": "default", "filename": "4x-UltraSharp.pth",
         "url": "https://example.com/4x.pth", "size": "67MB", "description": ""},
        {"name": "Face YOLO", "type": "Ultralytics", "base": "", "save_path": "ultralytics/bbox", "filename": "face_yolov8m.pt",
         "url": "https://example.com/face.pt", "size": "50MB", "description": "faces"}]}))
    found = manager.search_packs("detailers")
    assert [(p["title"], p["added"], p["description"]) for p in found] == [("Impact Pack", True, "Detailers and more")]
    assert [p["title"] for p in manager.search_packs("")] == ["Impact Pack", "Math Nodes"]  # a copied script can't be built in
    assert manager.packs_for(["FaceDetailer", "CM_Mul", "Nope"]) == {
        "FaceDetailer": [{"url": "https://github.com/x/Impact", "title": "Impact Pack", "stars": 3000},  # the original first
                         {"url": "https://github.com/fork/Bundle", "title": "A bundle", "stars": 4}],
        "CM_Mul": [{"url": "https://github.com/y/Math", "title": "Math Nodes", "stars": 0}], "Nope": []}
    assert [(m["name"], m["folder"]) for m in manager.search_models("")] == [("4x UltraSharp", "upscale_models"), ("Face YOLO", "ultralytics/bbox")]


def test_model_downloads_into_the_models_folder(cfg, tmp_path):
    data = b"x" * 3_000_000

    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path != "/m/model.safetensors":
                self.send_response(404)
                self.end_headers()
                return
            self.send_response(200)
            self.send_header("content-length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *a):
            pass

    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        url = f"http://127.0.0.1:{srv.server_address[1]}/m/model.safetensors"
        d = manager.start_download(url, "loras/sdxl")
        for _ in range(200):
            if d.state not in ("queued", "downloading"):
                break
            time.sleep(0.02)
        assert (d.state, d.done, d.total) == ("done", len(data), len(data))
        assert (tmp_path / "models" / "loras" / "sdxl" / "model.safetensors").read_bytes() == data
        with pytest.raises(manager.ManagerError, match="already exists"):
            manager.start_download(url, "loras/sdxl")
        bad = manager.start_download(url.replace("model", "nothing"), "loras")
        for _ in range(200):
            if bad.state == "failed":
                break
            time.sleep(0.02)
        assert bad.error == "The file is no longer on the site." and not list((tmp_path / "models" / "loras").glob("*.part"))
        for folder in ("../x", "", "loras/../.."):
            with pytest.raises(manager.ManagerError):
                manager.start_download(url, folder)
        with pytest.raises(manager.ManagerError, match="https"):
            manager.start_download("http://example.com/x.safetensors", "loras")
    finally:
        srv.shutdown()


def test_a_download_refused_for_want_of_a_key_says_where_the_key_goes_and_can_be_retried_or_removed(cfg, tmp_path, monkeypatch):
    """A site that asks for an account key: the download says which site and which setting, in a sentence. Once the
    key is there, Retry starts it again; a download that ended can be taken off the list."""
    from app import sources
    asked: list = []

    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            asked.append(self.headers.get("Authorization"))
            ok = self.headers.get("Authorization") == "Bearer right"
            self.send_response(200 if ok else 401)
            self.send_header("content-length", "3" if ok else "0")
            self.end_headers()
            if ok:
                self.wfile.write(b"abc")

        def log_message(self, *a):
            pass

    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    site = type("Site", (), {"token": "civitai", "label": "Civitai", "key_page": ""})()  # a site that takes a key, at the test's address
    monkeypatch.setattr(sources, "keyed", lambda url: site)
    monkeypatch.setattr(sources, "token_for", lambda url: key["now"])
    key = {"now": ""}

    def ended(d):
        for _ in range(200):
            if d.state not in ("queued", "downloading"):
                return d
            time.sleep(0.02)
        raise AssertionError("still downloading")
    try:
        url = f"http://127.0.0.1:{srv.server_address[1]}/m/lora.safetensors"
        d = ended(manager.start_download(url, "loras"))
        assert (d.state, d.key, d.site, d.error) == ("failed", "civitai", "Civitai", "Civitai asks for an API key to download this file.")
        assert d.key_page == "https://civitai.com/user/account"  # where to make one
        key["now"] = "wrong"
        d = ended(manager.retry_download(d.id, "wrong"))
        assert d.error == "Civitai refused the API key in Settings. The key may be wrong or expired."
        key["now"] = "right"
        old = d.id
        d = ended(manager.retry_download(d.id, "right"))
        assert d.state == "done" and old not in manager.downloads and (tmp_path / "models" / "loras" / "lora.safetensors").read_bytes() == b"abc"
        with pytest.raises(manager.ManagerError, match="Only a failed or cancelled"):
            manager.retry_download(d.id, "right")
        manager.cancel_download(d.id)  # ended: off the list
        assert d.id not in manager.downloads
    finally:
        srv.shutdown()


def _ranged_server(data: bytes, seen: list):
    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            r = self.headers.get("Range")
            seen.append(r)
            start = int(r[6:].split("-")[0]) if r else 0
            self.send_response(206 if start else 200)
            self.send_header("content-length", str(len(data) - start))
            self.end_headers()
            self.wfile.write(data[start:])

        def log_message(self, *a):
            pass

    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def _ended(d):
    for _ in range(300):
        if d.state not in ("queued", "downloading"):
            return d
        time.sleep(0.02)
    return d


def test_a_download_stopped_half_way_goes_on_from_what_it_had(cfg, tmp_path):
    """An update or a restart stopped it: the .part stays, and only the rest is asked for."""
    data, seen = bytes(range(256)) * 4000, []
    srv = _ranged_server(data, seen)
    try:
        part = tmp_path / "models" / "loras" / "big.safetensors.part"
        part.parent.mkdir(parents=True, exist_ok=True)
        part.write_bytes(data[:300_000])
        d = _ended(manager.start_download(f"http://127.0.0.1:{srv.server_address[1]}/big.safetensors", "loras"))
        assert d.state == "done" and seen == ["bytes=300000-"] and (d.done, d.total) == (len(data), len(data))
        assert (tmp_path / "models" / "loras" / "big.safetensors").read_bytes() == data and not part.exists()
    finally:
        srv.shutdown()


def test_a_download_goes_to_the_main_chosen_and_one_in_any_main_is_not_downloaded_again(cfg, tmp_path, monkeypatch):
    """Downloads go to the main Settings choose (folder 3 here, a second SSD), are taken up there after a restart,
    and a file any main has already is not downloaded again."""
    from app import folders
    data, seen = b"z" * 200_000, []
    ssd = tmp_path / "ssd"
    (ssd / folders.MARKER).parent.mkdir(parents=True)
    (ssd / folders.MARKER).write_text("fedcba9876543210\n")
    for k, v in (("MODELS3_ID", "fedcba9876543210"), ("MODELS3_ROLE", "main"), ("MODELS3_SUB", ""), ("MODELS3_DIR", "/mnt/ssd")):
        monkeypatch.setenv(k, v)
    monkeypatch.delenv("MODELS2_ID", raising=False)
    monkeypatch.setattr(folders, "MOUNTS", {2: tmp_path / "none", 3: ssd})
    monkeypatch.setattr(folders, "builtin_dir", lambda: tmp_path / "models")
    monkeypatch.setattr(folders, "downloads", lambda: folders.extra(3))
    srv = _ranged_server(data, seen)
    try:
        url = f"http://127.0.0.1:{srv.server_address[1]}/two.safetensors"
        d = _ended(manager.start_download(url, "vae"))
        assert d.state == "done" and d.slot == 3 and (ssd / "vae" / "two.safetensors").read_bytes() == data
        assert not (tmp_path / "models" / "vae" / "two.safetensors").exists()
        monkeypatch.setattr(folders, "downloads", lambda: None)  # (the built-in folder: it has no such file)
        with pytest.raises(manager.ManagerError, match="already exists"):
            manager.start_download(url, "vae")
        (ssd / "vae" / "again.safetensors.part").write_bytes(data[:1000])  # one on its way there when ComfyShelf stopped
        manager._kept_at().write_text(json.dumps([{"url": url.replace("two", "again"), "folder": "vae", "filename": "again.safetensors", "slot": 3}]))
        manager.downloads.clear()
        assert manager.resume_downloads() == 1
        again = _ended(next(iter(manager.downloads.values())))
        assert again.state == "done" and seen[-1] == "bytes=1000-" and (ssd / "vae" / "again.safetensors").exists()
    finally:
        srv.shutdown()


def test_downloads_on_their_way_are_taken_up_when_comfyshelf_starts_again(cfg, tmp_path):
    data, seen = b"y" * 500_000, []
    srv = _ranged_server(data, seen)
    try:
        url = f"http://127.0.0.1:{srv.server_address[1]}/again.safetensors"
        (tmp_path / "models" / "vae").mkdir(parents=True, exist_ok=True)
        (tmp_path / "models" / "vae" / "again.safetensors.part").write_bytes(data[:1000])
        manager._kept_at().write_text(json.dumps([{"url": url, "folder": "vae", "filename": "again.safetensors", "user": 1, "started": 5}]))
        manager.downloads.clear()
        assert manager.resume_downloads() == 1
        d = _ended(next(iter(manager.downloads.values())))
        assert d.state == "done" and seen == ["bytes=1000-"] and d.user == 1 and d.started == 5
        assert json.loads(manager._kept_at().read_text()) == []  # ended: nothing left to take up
    finally:
        srv.shutdown()


def test_a_cancelled_download_keeps_nothing(cfg, tmp_path):
    data, seen = b"z" * 50_000_000, []
    srv = _ranged_server(data, seen)
    try:
        d = manager.start_download(f"http://127.0.0.1:{srv.server_address[1]}/no.safetensors", "loras")
        for _ in range(200):
            if d.done:
                break
            time.sleep(0.01)
        manager.cancel_download(d.id)
        for _ in range(300):  # the download's thread stops at its next block, and takes its file away
            if not list((tmp_path / "models" / "loras").glob("no.*")):
                break
            time.sleep(0.02)
        assert d.state == "cancelled" and not list((tmp_path / "models" / "loras").glob("no.*"))
    finally:
        srv.shutdown()


def test_a_paused_download_stays_paused_through_a_restart_and_resumes_where_it_stopped(cfg, tmp_path):
    """Pause keeps what came (the .part) and stops asking the site; a restart lists it paused, without starting
    it; Resume asks the site for the rest only."""
    data, seen = bytes(range(256)) * 200_000, []  # 51 MB: still coming when it is paused
    srv = _ranged_server(data, seen)
    try:
        d = manager.start_download(f"http://127.0.0.1:{srv.server_address[1]}/p.safetensors", "loras", user=1)
        for _ in range(500):
            if d.done:
                break
            time.sleep(0.01)
        manager.pause_download(d.id)
        part = tmp_path / "models" / "loras" / "p.safetensors.part"
        for _ in range(300):  # its thread stops at its next block
            if part.exists() and part.stat().st_size == d.done:
                break
            time.sleep(0.02)
        time.sleep(0.2)
        had = part.stat().st_size
        assert d.state == "paused" and 0 < had < len(data) and had == d.done
        assert json.loads(manager._kept_at().read_text())[0]["paused"] is True
        manager.downloads.clear()  # a restart
        assert manager.resume_downloads() == 1
        again = next(iter(manager.downloads.values()))
        assert again.state == "paused" and again.done == had and again.user == 1 and len(seen) == 1  # listed, not asked for
        resumed = _ended(manager.resume_download(again.id, None))
        for _ in range(500):
            if resumed.state not in ("queued", "downloading"):
                break
            time.sleep(0.02)
        assert resumed.state == "done" and seen[-1] == f"bytes={had}-" and resumed.user == 1
        assert (tmp_path / "models" / "loras" / "p.safetensors").read_bytes() == data
    finally:
        srv.shutdown()


def test_a_paused_download_removed_takes_what_it_fetched_away(cfg, tmp_path):
    part = _kept(tmp_path, "q.safetensors", b"x" * 1000)
    d = manager.start_download("https://example.com/q.safetensors", "loras", paused=True)
    assert d.state == "paused" and d.done == 1000
    try:
        manager.start_download("https://example.com/q.safetensors", "loras")
        raise AssertionError("downloaded twice")
    except manager.ManagerError as e:
        assert "paused" in str(e)
    manager.cancel_download(d.id)
    assert d.id not in manager.downloads and not part.exists()


def _site(state: dict, seen: list):
    """A file site as Hugging Face is: /x redirects to /file, saying the file's sha256 (X-Linked-Etag); /file
    answers ranges, with an ETag, If-Range (a changed file comes whole), and 416 past its end."""
    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            data, etag = state["data"], state["etag"]
            if self.path.startswith("/x"):
                self.send_response(302)
                self.send_header("Location", "/file")
                if state.get("linked"):
                    self.send_header("X-Linked-Etag", f'"{state["linked"]}"')
                self.end_headers()
                return
            r, ir = self.headers.get("Range"), self.headers.get("If-Range")
            seen.append((r, ir))
            start = int(r[6:].split("-")[0]) if r and (ir is None or ir == etag) else 0
            if start >= len(data) and r:
                self.send_response(416)
                self.send_header("Content-Range", f"bytes */{len(data)}")
                self.end_headers()
                return
            self.send_response(206 if start else 200)
            self.send_header("ETag", etag)
            self.send_header("content-length", str(len(data) - start))
            self.end_headers()
            self.wfile.write(data[start:])

        def log_message(self, *a):
            pass

    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def _kept(tmp_path, name: str, body: bytes, validator: str | None = None) -> Path:
    part = tmp_path / "models" / "loras" / f"{name}.part"
    part.parent.mkdir(parents=True, exist_ok=True)
    part.write_bytes(body)
    if validator:
        part.with_name(part.name + ".json").write_text(json.dumps({"validator": validator}))
    return part


def test_a_kept_part_longer_than_the_file_there_now_is_not_installed(cfg, tmp_path):
    """A leftover of an older, bigger version: the site's 416 says the file is shorter, so it comes again whole."""
    state, seen = {"data": b"new" * 1000, "etag": '"v2"'}, []
    srv = _site(state, seen)
    try:
        _kept(tmp_path, "a.safetensors", b"old" * 2000)
        d = _ended(manager.start_download(f"http://127.0.0.1:{srv.server_address[1]}/file?a.safetensors", "loras", filename="a.safetensors"))
        assert d.state == "done" and (tmp_path / "models" / "loras" / "a.safetensors").read_bytes() == state["data"]
        assert seen == [("bytes=6000-", None), (None, None)]
    finally:
        srv.shutdown()


def test_a_kept_part_that_is_the_whole_file_is_installed(cfg, tmp_path):
    state, seen = {"data": b"z" * 3000, "etag": '"v1"'}, []
    srv = _site(state, seen)
    try:
        _kept(tmp_path, "b.safetensors", state["data"])
        d = _ended(manager.start_download(f"http://127.0.0.1:{srv.server_address[1]}/file?b", "loras", filename="b.safetensors"))
        assert d.state == "done" and (tmp_path / "models" / "loras" / "b.safetensors").read_bytes() == state["data"] and len(seen) == 1
    finally:
        srv.shutdown()


def test_a_file_changed_on_the_site_since_the_part_began_comes_again_whole(cfg, tmp_path):
    """If-Range: the kept start belongs to v1, the site has v2 now, and answers with the whole of v2."""
    state, seen = {"data": b"v2-data-" * 500, "etag": '"v2"'}, []
    srv = _site(state, seen)
    try:
        _kept(tmp_path, "c.safetensors", b"v1-data-" * 100, validator='"v1"')
        d = _ended(manager.start_download(f"http://127.0.0.1:{srv.server_address[1]}/file?c", "loras", filename="c.safetensors"))
        assert d.state == "done" and (tmp_path / "models" / "loras" / "c.safetensors").read_bytes() == state["data"]
        assert seen == [("bytes=800-", '"v1"')]
    finally:
        srv.shutdown()


def test_the_finished_file_is_checked_against_the_site_s_sha256(cfg, tmp_path):
    import hashlib
    state, seen = {"data": b"model bytes" * 300, "etag": '"v1"'}, []
    srv = _site(state, seen)
    url = f"http://127.0.0.1:{srv.server_address[1]}/x/"
    try:
        state["linked"] = hashlib.sha256(state["data"]).hexdigest()
        d = _ended(manager.start_download(url + "good.safetensors", "loras"))
        assert d.state == "done" and (tmp_path / "models" / "loras" / "good.safetensors").exists()
        state["linked"] = hashlib.sha256(b"something else").hexdigest()
        d = _ended(manager.start_download(url + "bad.safetensors", "loras"))
        assert d.state == "failed" and "checksum" in d.error
        assert not list((tmp_path / "models" / "loras").glob("bad.safetensors*"))  # nothing of it kept
    finally:
        srv.shutdown()


def test_unfinished_downloads_are_listed_and_deleted_but_not_one_on_its_way(cfg, tmp_path):
    loras = tmp_path / "models" / "loras"
    loras.mkdir(parents=True, exist_ok=True)
    (loras / "left.safetensors.part").write_bytes(b"x" * 10)
    (loras / "left.safetensors.part.json").write_text("{}")
    (loras / "going.safetensors.part").write_bytes(b"y" * 5)
    going = manager.Download("g1", "https://x/going.safetensors", "loras", "going.safetensors", state="downloading")
    manager.downloads["g1"] = going
    try:
        assert manager.partials() == [{"folder": "loras", "name": "left.safetensors", "size": 10}]
        assert manager.delete_partials() == 1
        assert not (loras / "left.safetensors.part").exists() and not (loras / "left.safetensors.part.json").exists()
        assert (loras / "going.safetensors.part").exists()
    finally:
        manager.downloads.pop("g1", None)


def test_a_failed_download_removed_takes_what_it_fetched_with_it(cfg, tmp_path):
    loras = tmp_path / "models" / "loras"
    loras.mkdir(parents=True, exist_ok=True)
    (loras / "gave.safetensors.part").write_bytes(b"z" * 7)
    manager.downloads["f1"] = manager.Download("f1", "https://x/gave.safetensors", "loras", "gave.safetensors", state="failed")
    manager.cancel_download("f1")
    assert "f1" not in manager.downloads and not (loras / "gave.safetensors.part").exists()


def _safetensors(*keys: str) -> bytes:
    head = json.dumps({k: {"dtype": "F16", "shape": [1], "data_offsets": [2 * i, 2 * i + 2]} for i, k in enumerate(keys)}).encode()
    return len(head).to_bytes(8, "little") + head + b"\0\0" * len(keys)


def test_a_diffusion_model_meant_for_checkpoints_goes_to_diffusion_models(cfg, tmp_path):
    files = {"/wan_high.safetensors": _safetensors("blocks.0.self_attn.q.weight", "head.head.weight"),  # a Wan finetune: the model alone
             "/sdxl.safetensors": _safetensors("model.diffusion_model.out.0.weight", "first_stage_model.decoder.conv_in.weight")}  # a whole checkpoint

    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            body = files[self.path]
            self.send_response(200)
            self.send_header("content-length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass

    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        base = f"http://127.0.0.1:{srv.server_address[1]}"
        got = [manager.start_download(base + p, "checkpoints/wan") for p in files]
        for _ in range(200):
            if all(d.state not in ("queued", "downloading") for d in got):
                break
            time.sleep(0.02)
        assert [d.state for d in got] == ["done", "done"]
        assert (tmp_path / "models" / "diffusion_models" / "wan" / "wan_high.safetensors").exists() and got[0].folder == "diffusion_models/wan"
        assert (tmp_path / "models" / "checkpoints" / "wan" / "sdxl.safetensors").exists() and got[1].folder == "checkpoints/wan"
        assert manager.diffusion_only(Path("x.gguf"))
    finally:
        srv.shutdown()


def test_downloads_that_end_together_leave_none_written_down_as_on_its_way(cfg, monkeypatch):
    """Two that end at once both write the list: the later one's holds, or a finished one would start again at the next start."""
    import json
    import threading
    for k in range(8):
        manager.downloads[f"d{k}"] = manager.Download(f"d{k}", f"https://x/{k}.safetensors", "loras", f"{k}.safetensors", state="downloading")
    real, gate = json.dumps, threading.Barrier(8)

    def slow(v, *a, **kw):
        if isinstance(v, list) and len(v) > 0:
            time.sleep(0.02 * len(v))  # an older, longer list takes longer to write
        return real(v, *a, **kw)
    monkeypatch.setattr(manager.json, "dumps", slow)

    def end(d):
        gate.wait()
        d.state = "done"
        manager._keep()
    ts = [threading.Thread(target=end, args=(d,)) for d in list(manager.downloads.values())]
    [x.start() for x in ts]
    [x.join() for x in ts]
    assert json.loads(manager._kept_at().read_text()) == []


def test_a_hugging_face_model_whose_license_must_be_accepted_says_so_and_where():
    d = manager.Download("x", "https://huggingface.co/Lightricks/LTX-2.5/resolve/main/vae/ltx-2.5-video-vae-bf16.safetensors", "vae", "v.safetensors")
    said = manager._refused(d, 403, "Forbidden", True, "GatedRepo")
    assert said.startswith("This model asks you to accept its license first.") and d.key_page == "https://huggingface.co/Lightricks/LTX-2.5"
    other = manager.Download("y", "https://huggingface.co/a/b/resolve/main/c.safetensors", "vae", "c.safetensors")
    assert "license" not in manager._refused(other, 404, "Not Found", True, "")


def test_a_finished_build_makes_the_engine_say_its_nodes_again(monkeypatch):
    """After a build the engine may have other packs: what it said of its nodes before (kept to answer at once while
    it restarts) is dropped, so the Manager says which packs are loaded as they are now."""
    import threading
    import time

    from app import manager
    states = iter([{"running": True}, {"running": True}, {"running": False, "ok": True}])
    dropped = threading.Event()
    monkeypatch.setattr(manager, "build_status", lambda: next(states, {"running": False, "ok": True}))
    monkeypatch.setattr(manager, "tailscale", lambda: {})
    monkeypatch.setattr(manager, "_engines_look_again", dropped.set)
    monkeypatch.setattr(manager.time, "sleep", lambda s: None)
    monkeypatch.setattr(manager, "_follow_until", [time.monotonic()])
    manager.follow()
    assert dropped.wait(5)
