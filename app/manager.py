"""The Manager: what the engine is built with (ComfyUI's release, custom node packs), the catalogue of packs and
models to choose from, model downloads, and applying changes (the builder rebuilds and restarts the engine).

The engine is an image built from two files in ENGINE_CONFIG (DATA_DIR/engine): comfyui.txt (a release tag or a
commit) and packs.txt (a git URL and a commit per line, comments above each). What the running engine was built
from is in built/ (written after each successful build): the difference is what "Apply" would change.
Catalogues: ComfyUI-Manager's lists (custom nodes, which pack has which node, models), cached for a day."""
from __future__ import annotations

import errno
import http.client
import json
import logging
import os
import re
import shutil
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from . import hashes, prefs, shelf_token

log = logging.getLogger("comfyshelf.downloads")

MANAGER_RAW = "https://raw.githubusercontent.com/Comfy-Org/ComfyUI-Manager/main/"
LISTS = {"nodes": "custom-node-list.json", "node_map": "extension-node-map.json", "models": "model-list.json", "stats": "github-stats.json"}
RELEASES = "https://api.github.com/repos/Comfy-Org/ComfyUI/releases?per_page=15"
CACHE_S = 24 * 3600
UA = {"User-Agent": "ComfyShelf"}


class ManagerError(ValueError):
    pass


def config_dir() -> Path:
    return Path(os.environ.get("ENGINE_CONFIG") or "/engine")


# ---------------------------------------------------------------- the engine's config
@dataclass
class Pack:
    url: str
    commit: str
    notes: list[str] = field(default_factory=list)  # the comment lines above it

    @property
    def dir(self) -> str:
        """Its folder in custom_nodes (what object_info's python_module names)."""
        return self.url.rstrip("/").removesuffix(".git").rsplit("/", 1)[-1]


def _norm(url: str) -> str:
    return url.strip().rstrip("/").removesuffix(".git").lower()


def read_packs(folder: Path | None = None) -> tuple[list[str], list[Pack]]:
    """The packs list: its header comments, and each pack (with the comments just above it)."""
    f = (folder or config_dir()) / "packs.txt"
    if not f.exists():
        return [], []
    head, packs, notes, started = [], [], [], False
    for line in f.read_text().splitlines():
        s = line.strip()
        if not s:
            if not started:
                head += notes + [""]
                notes = []
            continue
        if s.startswith("#"):
            notes.append(s)
            continue
        url, _, commit = s.partition(" ")
        packs.append(Pack(url, commit.strip(), notes))
        notes, started = [], True
    return [h for h in head if h or head], packs


def write_packs(head: list[str], packs: list[Pack]) -> None:
    lines = [*head]
    if lines and lines[-1] != "":
        lines.append("")
    for p in packs:
        lines += [*p.notes, f"{p.url} {p.commit}"]
    (config_dir() / "packs.txt").write_text("\n".join(lines).rstrip("\n") + "\n")


def read_version(folder: Path | None = None) -> str | None:
    f = (folder or config_dir()) / "comfyui.txt"
    if not f.exists():
        return None
    return next((s.strip() for s in f.read_text().splitlines() if s.strip() and not s.strip().startswith("#")), None)


def write_version(v: str) -> None:
    f = config_dir() / "comfyui.txt"
    keep = [s for s in (f.read_text().splitlines() if f.exists() else []) if s.strip().startswith("#")]
    f.write_text("\n".join([*keep, v.strip()]) + "\n")


def pending() -> dict:
    """What applying would change: the release, and packs added, removed or moved to another commit."""
    built = config_dir() / "built"
    now_v, then_v = read_version(), read_version(built) if built.exists() else None
    _, now = read_packs()
    _, then = read_packs(built) if built.exists() else ([], [])
    a, b = {_norm(p.url): p for p in now}, {_norm(p.url): p for p in then}
    return {
        "known": built.exists(),
        "comfyui": [then_v, now_v] if then_v != now_v else None,
        "added": [a[k].url for k in a if k not in b],
        "removed": [b[k].url for k in b if k not in a],
        "changed": [a[k].url for k in a if k in b and a[k].commit != b[k].commit],
    }


# ---------------------------------------------------------------- a repository's latest commit (git's own HTTP)
def head_commit(url: str, timeout: float = 20) -> str:
    """The commit a repository's default branch points at (git ls-remote, over git's smart HTTP)."""
    u = url.strip().rstrip("/").removesuffix(".git") + ".git/info/refs?service=git-upload-pack"
    if not _web(u) or not re.match(r"^https?://[\w.:-]+/[\w./~-]+$", u.split("?")[0]):
        raise ManagerError(f"{url} is not a git address.")
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=timeout) as r:
            body = r.read()
    except (urllib.error.URLError, TimeoutError, OSError):
        raise ManagerError(f"{url} could not be reached.") from None
    sha = head_of(body)
    if not sha:
        raise ManagerError(f"{url} has no default branch.")
    return sha


def _web(url: str) -> bool:
    """https, or plain http to this machine."""
    p = urllib.parse.urlparse(url)
    return p.scheme == "https" or (p.scheme == "http" and p.hostname in ("127.0.0.1", "localhost"))


def head_of(body: bytes) -> str | None:
    """The HEAD commit in git's ref advertisement: pkt-lines "# service=...", a flush, then
    "<sha> HEAD\0capabilities", "<sha> refs/..."."""
    i = 0
    while i + 4 <= len(body):
        n = int(body[i:i + 4], 16) if body[i:i + 4] != b"0000" else 0
        if n == 0:
            i += 4
            continue
        line = body[i + 4:i + n].split(b"\0")[0].decode(errors="replace").strip()
        i += n
        sha, _, ref = line.partition(" ")
        if ref == "HEAD" and re.fullmatch(r"[0-9a-f]{40}", sha):
            return sha
    return None


# ---------------------------------------------------------------- catalogues
def _cache_dir() -> Path:
    from . import context
    d = context.settings.data_dir / "manager"
    d.mkdir(parents=True, exist_ok=True)
    return d


_lists: dict[str, tuple[float, object]] = {}
_lists_lock = threading.Lock()


def catalogue(name: str, fresh: bool = False):
    """One of ComfyUI-Manager's lists, cached a day (in memory and on disk); the cached one when offline."""
    with _lists_lock:
        hit = _lists.get(name)
        if hit and not fresh and time.time() - hit[0] < CACHE_S:
            return hit[1]
        f = _cache_dir() / LISTS[name]
        if f.exists() and not fresh and time.time() - f.stat().st_mtime < CACHE_S:
            data = json.loads(f.read_text())
        else:
            try:
                with urllib.request.urlopen(urllib.request.Request(MANAGER_RAW + LISTS[name], headers=UA), timeout=30) as r:
                    raw = r.read()
                data = json.loads(raw)
                f.write_bytes(raw)
            except (urllib.error.URLError, TimeoutError, OSError, ValueError):
                if not f.exists():
                    raise ManagerError(f"The {name} list could not be reached.") from None
                data = json.loads(f.read_text())
        _lists[name] = (time.time(), data)
        return data


def _git_packs() -> list[dict]:
    """Packs that install by cloning their repository (what the engine's build can do)."""
    out = []
    for p in catalogue("nodes").get("custom_nodes", []):
        if p.get("install_type") != "git-clone":
            continue
        url = next((f for f in p.get("files") or [] if f.startswith("https://")), p.get("reference"))
        if url:
            out.append({"url": url.rstrip("/").removesuffix(".git"), "title": p.get("title") or url.rsplit("/", 1)[-1],
                        "author": p.get("author") or "", "description": re.sub(r"<[^>]+>", "", p.get("description") or "")[:400]})
    return out


def search_packs(q: str, limit: int = 60) -> list[dict]:
    words = q.lower().split()
    have = {_norm(p.url) for p in read_packs()[1]}
    hits = []
    for p in _git_packs():
        text = f"{p['title']} {p['author']} {p['url']} {p['description']}".lower()
        if all(w in text for w in words):
            score = (10 if words and all(w in p["title"].lower() for w in words) else 0)
            hits.append((-score, p["title"].lower(), {**p, "added": _norm(p["url"]) in have}))
    hits.sort(key=lambda h: h[:2])
    return [h[2] for h in hits[:limit]]


def _stars() -> dict[str, int]:
    """Each pack's GitHub stars (ComfyUI-Manager's stats), by URL; none when the list isn't reachable."""
    try:
        return {_norm(u): int((v or {}).get("stars") or 0) for u, v in catalogue("stats").items()}
    except (ManagerError, AttributeError, TypeError, ValueError):
        return {}


def packs_for(types: list[str]) -> dict[str, list[dict]]:
    """Which packs have these node types (ComfyUI-Manager's map, and the patterns some packs declare), the most
    starred first: many packs copy a popular node (forks, bundles), the original is nearly always the most starred."""
    m = catalogue("node_map")
    stars = _stars()
    titles = {_norm(p["url"]): p["title"] for p in _git_packs()}
    out: dict[str, list[dict]] = {}
    for t in types:
        found = []
        for url, (names, meta) in m.items():
            pat = (meta or {}).get("nodename_pattern")
            if t in names or (pat and re.search(pat, t)):
                found.append({"url": url, "title": titles.get(_norm(url)) or (meta or {}).get("title_aux") or url.rsplit("/", 1)[-1],
                              "stars": stars.get(_norm(url), 0)})
        out[t] = sorted(found, key=lambda p: -p["stars"])
    return out


def releases() -> list[str]:
    """ComfyUI's latest release tags, newest first."""
    try:
        with urllib.request.urlopen(urllib.request.Request(RELEASES, headers={**UA, "Accept": "application/vnd.github+json"}), timeout=20) as r:
            return [x["tag_name"] for x in json.loads(r.read()) if not x.get("prerelease") and not x.get("draft")]
    except (urllib.error.URLError, TimeoutError, OSError, ValueError):
        raise ManagerError("The list of ComfyUI releases could not be reached.") from None


# ---------------------------------------------------------------- packs: add, remove, update
def add_pack(url: str, commit: str | None = None, note: str | None = None) -> Pack:
    url = url.strip().rstrip("/").removesuffix(".git")
    head, packs = read_packs()
    if any(_norm(p.url) == _norm(url) for p in packs):
        raise ManagerError("This node pack is already in the engine.")
    p = Pack(url, commit or head_commit(url), [f"# {note}"] if note else [])
    write_packs(head, [*packs, p])
    return p


def remove_pack(url: str) -> None:
    head, packs = read_packs()
    keep = [p for p in packs if _norm(p.url) != _norm(url)]
    if len(keep) == len(packs):
        raise ManagerError("This node pack is not in the engine.")
    write_packs(head, keep)


def update_pack(url: str) -> Pack:
    head, packs = read_packs()
    p = next((p for p in packs if _norm(p.url) == _norm(url)), None)
    if p is None:
        raise ManagerError("This node pack is not in the engine.")
    p.commit = head_commit(p.url)
    write_packs(head, packs)
    return p


def update_engine(comfyui: str | None, packs: dict[str, str]) -> None:
    """ComfyUI's release (None: as it is) and these packs ({url: commit}) set to exactly the versions named, and the
    engine rebuilt with them. Nothing is set while the builder is busy, so a refused update changes nothing."""
    if build_status().get("running"):
        raise ManagerError("A build is running. Try again when the build has finished.")
    head, now = read_packs()
    want = {_norm(u): sha for u, sha in packs.items()}
    if set(want) - {_norm(p.url) for p in now}:
        raise ManagerError("One of these node packs is not in the engine any more. Check for updates again.")
    if want:
        for p in now:
            p.commit = want.get(_norm(p.url), p.commit)
        write_packs(head, now)
    if comfyui:
        write_version(comfyui)
    apply()


# ---------------------------------------------------------------- the builder
def _builder(method: str, path: str, body: dict | None = None, timeout: float = 10) -> tuple[int, dict]:
    base = os.environ.get("BUILDER_URL") or "http://127.0.0.1:8866"
    data = json.dumps(body).encode() if body is not None else b"" if method == "POST" else None
    req = urllib.request.Request(base + path, method=method, data=data, headers={"content-type": "application/json", **shelf_token.headers()})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            out = r.status, json.loads(r.read() or b"{}")
        if method == "POST" and out[0] < 300:
            follow()  # it may have begun a task: the pages are told how it goes
        return out
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")
    except (urllib.error.URLError, TimeoutError, OSError):
        raise ManagerError("The builder is not running. Run ./shelf restart on the server.") from None


def apply() -> None:
    code, body = _builder("POST", "/build")
    if code == 409:
        raise ManagerError("A build is already running.")
    if code >= 300:
        raise ManagerError(body.get("error") or f"The builder answered with error {code}.")



_sizes: dict[str, int | None] = {}


def size_at(url: str) -> int | None:
    """How large a file to download is, as its site says (asked once). None: it does not say."""
    if url not in _sizes:
        if not url.startswith("https://"):
            return None
        try:
            req = urllib.request.Request(url, headers=UA, method="HEAD")
            req.seen = {}  # type: ignore[attr-defined]
            with _OPENER.open(req, timeout=8) as r:
                size = r.headers.get("content-length")
                _sizes[url] = int(size) if size and size.isdigit() else None
        except (OSError, ValueError):  # not now (no network, a file that asks for a key): asked again another time
            return None
    return _sizes[url]


_following = threading.Lock()
_follow_until = [0.0]  # followed at least until then: each request to the builder moves it on


def follow() -> None:
    """What the builder was just asked to do (a build, HADM's container, Tailscale, the cards...), followed until it
    ends: the builder is another process, so its state is asked for here, once a second, and said to the pages when
    it changed (build.changed). One look for every page, however many asked: each ask keeps the one follower going
    for a few seconds more (a task the builder has not begun yet is waited for). Tailscale starting or waiting for
    its sign-in (done in another tab) is followed too, until it runs or is off."""
    _follow_until[0] = time.monotonic() + 5
    if not _following.acquire(blocking=False):
        return  # the one following now goes on until then

    def go():
        from . import events
        seen, building = None, False
        try:
            for _ in range(4 * 3600):  # a task takes minutes, a sign-in a while; never forever
                try:
                    now = build_status()
                except ManagerError:
                    now = None
                if building and now is not None and not now.get("running"):  # a build ended: the engine may have
                    _engines_look_again()  # other packs now, so what it said of its nodes before is not given again
                building = bool(now and now.get("running"))
                try:
                    ts = tailscale().get("state")
                except Exception:  # noqa: BLE001 - no Tailscale here
                    ts = None
                key = json.dumps([now, ts], sort_keys=True, default=str)
                if key != seen:
                    seen = key
                    events.emit("build.changed")
                busy = (now is not None and now.get("running")) or ts in ("starting", "login")
                if not busy and time.monotonic() > _follow_until[0]:
                    return
                time.sleep(1)
        finally:
            _following.release()
            if time.monotonic() < _follow_until[0]:  # asked again as this one ended: followed again
                follow()
    threading.Thread(target=go, daemon=True, name="builder-follow").start()


def build_status() -> dict:
    return _builder("GET", "/status")[1]


def remote() -> dict:
    """Whether other devices can reach the page, and at what address."""
    return _builder("GET", "/remote")[1]


def set_remote(on: bool) -> None:
    code, body = _builder("POST", "/remote", {"on": on})
    if code == 409:
        raise ManagerError("A build is running. Try again when the build has finished.")
    if code >= 300:
        raise ManagerError(body.get("error") or f"The builder answered with error {code}.")


def tailscale() -> dict:
    """The page's Tailscale node (the builder asks it): off, starting, login (a link), no-https, running (an address)."""
    code, body = _builder("GET", "/tailscale", timeout=25)
    if code >= 300 or body.get("state") not in ("off", "starting", "login", "no-https", "running"):
        raise ManagerError("The builder is too old for Tailscale. Run ./shelf on the server to rebuild the builder.")
    return body


def set_hadm(on: bool) -> None:
    """HADM's container (Inspect's checker) built and started, or stopped (the builder runs ./shelf hadm)."""
    code, body = _builder("POST", "/hadm", {"on": on})
    if code == 409:
        raise ManagerError("A build is running. Try again when the build has finished.")
    if code >= 300:
        raise ManagerError(body.get("error") or f"The builder answered with error {code}.")


def set_tailscale(on: bool) -> None:
    code, body = _builder("POST", "/tailscale", {"on": on})
    if code == 409:
        raise ManagerError("A build is running. Try again when the build has finished.")
    if code >= 300:
        raise ManagerError(body.get("error") or f"The builder answered with error {code}.")


def local_packs() -> list[str]:
    """Your own packs: the folders in custom_nodes/ (mounted at LOCAL_NODES), built into the engine as they are."""
    root = Path(os.environ.get("LOCAL_NODES") or "/custom_nodes")
    return sorted(d.name for d in root.iterdir() if d.is_dir() and not d.name.startswith((".", "__"))) if root.is_dir() else []


def cards() -> list[dict]:
    """Every card of the machine that can have an engine, and whether it has one: [{n, used, device}] (the builder
    asks ./shelf). [] where the builder is too old to say."""
    code, body = _builder("GET", "/cards", timeout=130)
    return body.get("cards") or [] if code < 300 else []


def set_cards(want) -> None:
    """Which cards have an engine: "all", or their numbers. The engines are made again, and the app with them."""
    code, body = _builder("POST", "/cards", {"cards": want})
    if code == 409:
        raise ManagerError("A build is running. Try again when the build has finished.")
    if code == 404:
        raise ManagerError("The builder is too old to choose cards. Run ./shelf on the server to rebuild the builder.")
    if code >= 300:
        raise ManagerError(body.get("error") or f"The builder answered with error {code}.")


def engine(action: str, service: str | None = None) -> None:
    """The engine started, stopped or restarted (by the builder). service: one card's engine alone."""
    from urllib.parse import quote
    code, body = _builder("POST", f"/engine/{action}" + (f"?service={quote(service)}" if service else ""))
    if code == 409:
        raise ManagerError("A build is running. Try again when the build has finished.")
    if code >= 300:
        raise ManagerError(body.get("error") or f"The builder answered with error {code}.")


def models_folder(slot: int, folder: str, role: str) -> None:
    """Model folder 2 or 3 set by the builder (./shelf folder): empty for none. The API and engines start again with it."""
    code, body = _builder("POST", "/folder", {"slot": slot, "folder": folder, "role": role})
    if code == 409:
        raise ManagerError("A build is running. Try again when the build has finished.")
    if code >= 300:
        raise ManagerError(body.get("error") or f"The builder answered with error {code}.")


def output_folder(folder: str) -> None:
    """The output folder set by the builder (./shelf output): empty for inside ComfyShelf's data. Its files move
    there, and the API and the editor start again with it."""
    code, body = _builder("POST", "/output", {"folder": folder})
    if code == 409:
        raise ManagerError("A build is running. Try again when the build has finished.")
    if code >= 300:
        raise ManagerError(body.get("error") or f"The builder answered with error {code}.")


def shelf_updates() -> dict:
    """What updating ComfyShelf would bring, as the builder has the launcher look: {at, date, behind, changes}."""
    code, body = _builder("GET", "/update", timeout=100)
    if code == 404:
        raise ManagerError("ComfyShelf's builder is from an older version. Run ./shelf update on the server once.")
    if code >= 300 or body.get("error"):
        raise ManagerError(body.get("error") or f"The builder answered with error {code}.")
    return body


def update_shelf() -> None:
    """ComfyShelf updated by the builder (./shelf update): fetched, built, and started again."""
    code, body = _builder("POST", "/update")
    if code == 409:
        raise ManagerError("A build is running. Try again when the build has finished.")
    if code >= 300:
        raise ManagerError(body.get("error") or f"The builder answered with error {code}.")


def side(cards: dict[int, int]) -> None:
    """As many side engines running on each card (from 1) as asked (0: none), by the builder."""
    code, body = _builder("POST", "/side", {"cards": {str(k): int(n) for k, n in cards.items()}})
    if code == 409:
        raise ManagerError("A build is running. Try again when the build has finished.")
    if code >= 300:
        raise ManagerError(body.get("error") or f"The builder answered with error {code}.")


# ---------------------------------------------------------------- bringing in a ComfyUI install (./shelf import)
def import_check(folder: str) -> dict:
    """What bringing in the ComfyUI at FOLDER would do: whether it is one, its models' and images' size and files,
    whether they can be hard-linked here (link) or must be copied (another disk), workflows, packs."""
    code, body = _builder("GET", "/import?" + urllib.parse.urlencode({"folder": folder}), timeout=600)
    if code >= 300 or "error" in body:
        raise ManagerError(body.get("error") or f"The builder answered with error {code}.")
    return body


def import_found() -> list[str]:
    """The ComfyUI installs on this machine (a running one first)."""
    code, body = _builder("GET", "/import/find", timeout=300)
    return body.get("folders") or [] if code < 300 else []


def start_import(folder: str) -> None:
    code, body = _builder("POST", "/import", {"folder": folder})
    if code == 409:
        raise ManagerError("A build is running. Try again when the build has finished.")
    if code >= 300:
        raise ManagerError(body.get("error") or f"The builder answered with error {code}.")


# ---------------------------------------------------------------- models: the catalogue, downloads
FOLDERS = {"checkpoint": "checkpoints", "checkpoints": "checkpoints", "lora": "loras", "loras": "loras", "vae": "vae",
           "upscale": "upscale_models", "upscale_models": "upscale_models", "controlnet": "controlnet", "clip": "text_encoders",
           "text_encoders": "text_encoders", "unet": "diffusion_models", "diffusion_model": "diffusion_models",
           "diffusion_models": "diffusion_models", "embeddings": "embeddings", "embedding": "embeddings", "clip_vision": "clip_vision",
           "ipadapter": "ipadapter", "gligen": "gligen", "vae_approx": "vae_approx", "taesd": "vae_approx", "sam": "sams",
           "ultralytics": "ultralytics", "photomaker": "photomaker", "style_models": "style_models", "hypernetwork": "hypernetworks",
           "ip-adapter": "ipadapter", "t2i-adapter": "controlnet", "insightface": "insightface", "animatediff": "animatediff_models",
           "motion_lora": "animatediff_motion_lora", "face_restore": "facerestore_models", "sam2": "sams", "sam2.1": "sams", "unclip": "checkpoints"}


def model_folder(m: dict) -> str:
    """Where a catalogue model goes in the models folder."""
    sp = (m.get("save_path") or "default").strip("/")
    if sp and sp != "default":
        return sp.removeprefix("models/")
    t = (m.get("type") or "").lower().replace(" ", "_")
    return FOLDERS.get(t, t or "other")


def search_models(q: str, limit: int = 80) -> list[dict]:
    words, out = q.lower().split(), []
    for m in catalogue("models").get("models", []):
        text = f"{m.get('name', '')} {m.get('filename', '')} {m.get('type', '')} {m.get('base', '')} {m.get('description', '')}".lower()
        if all(w in text for w in words):
            out.append({"name": m.get("name") or m.get("filename"), "type": m.get("type") or "", "base": m.get("base") or "",
                        "filename": m.get("filename") or "", "url": m.get("url") or "", "size": m.get("size") or "",
                        "description": (m.get("description") or "")[:300], "folder": model_folder(m)})
        if len(out) >= limit:
            break
    return out


@dataclass
class Download:
    id: str
    url: str
    folder: str
    filename: str
    total: int = 0
    done: int = 0
    state: str = "queued"  # queued, downloading, paused, done, failed, cancelled
    error: str | None = None
    started: float = field(default_factory=time.time)
    user: int | None = None  # who started it: told when it ends (notify.py)
    key: str | None = None   # refused for want of an account key: the setting it goes in (comfy.tokens.<name>)
    site: str | None = None  # ...the site's name
    key_page: str | None = None  # ...and where an account makes its key
    slot: int = 1            # the main model folder it goes to (app/folders.py): 1 the built-in folder, 2 or 3


downloads: dict[str, Download] = {}


def _kept_at() -> Path:
    from . import context
    return context.settings.data_dir / "downloads.json"


GOING = ("queued", "downloading")
HELD = (*GOING, "paused")  # a file one of these is writing to: not downloaded twice, not a leftover


_keep_lock = threading.Lock()


def _keep() -> None:
    """The downloads on their way or paused, written down: ComfyShelf started again (an update, a restart) takes
    them up, a paused one still paused."""
    with _keep_lock:  # one writer at a time, each with the list as it is then: two that end together left the older one
        going = [{"url": d.url, "folder": d.folder, "filename": d.filename, "user": d.user, "started": d.started, "paused": d.state == "paused",
                  "slot": d.slot}
                 for d in list(downloads.values()) if d.state in HELD]
        try:
            p = _kept_at()
            p.parent.mkdir(parents=True, exist_ok=True)
            tmp = p.with_name(p.name + ".new")
            tmp.write_text(json.dumps(going))
            tmp.replace(p)
        except OSError:  # a read-only data folder: downloads are not taken up after a restart, nothing else changes
            pass


def resume_downloads() -> int:
    """The downloads that were on their way when ComfyShelf stopped, started again: each goes on from its .part.
    One that was paused is listed paused, to be resumed."""
    try:
        kept = json.loads(_kept_at().read_text())
    except (OSError, ValueError):
        return 0
    from . import sources
    n = 0
    for k in kept:
        try:
            d = start_download(k["url"], k["folder"], k["filename"], sources.token_for(k["url"]) or None, user=k.get("user"),
                               paused=bool(k.get("paused")), slot=int(k.get("slot") or 1))
        except (ManagerError, KeyError):
            continue
        d.started = k.get("started") or d.started
        n += 1
    return n


def shown(d: Download) -> dict:
    """A download as the page lists it (who started it stays here: notify.py tells them)."""
    return {k: v for k, v in vars(d).items() if k != "user"}
_dl_lock = threading.Lock()
_SAFE = re.compile(r"^[\w .()+,@=-]+$")


def _models_root() -> Path:
    """The built-in model folder."""
    from . import context
    root = (context.settings.comfy_dir / "models") if context.settings.comfy_dir else context.settings.data_dir / "models-downloads"
    return root


def _root(slot: int) -> Path:
    """A main model folder by its slot (app/folders.py): the built-in one for 1, or for a slot that is not a main."""
    from . import folders
    f = folders.at(slot) if slot != 1 else None
    return f.path if f else _models_root()


def _roots() -> list[Path]:
    """Every main model folder that can be reached, the built-in one first."""
    from . import folders
    return [_models_root(), *(f.path for f in folders.mains() if f.slot != 1 and f.reachable())]


def start_download(url: str, folder: str, filename: str | None = None, token: str | None = None, user: int | None = None,
                   paused: bool = False, slot: int | None = None) -> Download:
    """paused: listed, not started (one that was paused when ComfyShelf stopped): what its .part holds is counted.
    slot: the main it goes to (one taken up again: where its .part is); else the one Settings choose."""
    if not _web(url):
        raise ManagerError("The address must start with https://.")
    name = filename or urllib.parse.unquote(urllib.parse.urlparse(url).path.rsplit("/", 1)[-1])
    parts = [p for p in folder.strip("/").split("/") if p]
    if not name or not _SAFE.match(name) or not parts or any(p in ("..", ".") or not _SAFE.match(p) for p in parts):
        raise ManagerError("Enter a file name and a folder of the models folder, such as loras or checkpoints/sdxl.")
    if slot is None:
        from . import folders
        f = folders.downloads()
        slot = f.slot if f else 1
    dest = _root(slot).joinpath(*parts, name)
    if any(r.joinpath(*parts, name).exists() for r in _roots()):
        raise ManagerError(f"{'/'.join(parts)}/{name} already exists.")
    from . import users
    w = users.current()
    d = Download(uuid.uuid4().hex[:12], url, "/".join(parts), name, user=w.user["id"] if w else user, slot=slot)
    with _dl_lock:
        if any(x.state in HELD and x.folder == d.folder and x.filename == name for x in downloads.values()):
            raise ManagerError("This file is already being downloaded. A paused download is resumed in Downloads.")
        downloads[d.id] = d
    if paused:
        part = dest.with_name(dest.name + ".part")
        d.state, d.done = "paused", part.stat().st_size if part.exists() else 0
        _keep()
        return d
    _keep()
    threading.Thread(target=_download, args=(d, dest, token), daemon=True).start()
    from . import events
    events.emit("download.started", None, name=d.filename, user=d.user)  # every page shows it on its way at once
    return d


class _KeyStaysHome(urllib.request.HTTPRedirectHandler):
    """A redirect to another site (a model site's file store) goes without the account key."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        new = super().redirect_request(req, fp, code, msg, headers, newurl)
        if new is not None and urllib.parse.urlsplit(newurl).hostname != urllib.parse.urlsplit(req.full_url).hostname:
            new.headers.pop("Authorization", None)
            new.unredirected_hdrs.pop("Authorization", None)
        seen = getattr(req, "seen", None)  # what the first request wants to know of the redirects on the way
        if new is not None and seen is not None:
            new.seen = seen
            linked = headers.get("X-Linked-Etag")  # Hugging Face: the file's sha256, said before sending it elsewhere
            if linked and "sha256" not in seen and re.fullmatch(r'"?[0-9a-f]{64}"?', linked):
                seen["sha256"] = linked.strip('"')
        return new


_OPENER = urllib.request.build_opener(_KeyStaysHome)


class _Paused(Exception):
    """Paused: the download stops, and its .part stays for Resume."""


class _Changed(Exception):
    """What the .part holds is not the start of the file the site has now: it is fetched again from the start."""


def _part_meta(part: Path) -> Path:
    return part.with_name(part.name + ".json")  # beside the .part: what the site said of the file it came from


def _drop_part(part: Path) -> None:
    part.unlink(missing_ok=True)
    _part_meta(part).unlink(missing_ok=True)


def _validator(headers) -> str | None:
    """What says the file is the same one later (If-Range): a strong ETag, else the date it was last changed."""
    etag = headers.get("ETag")
    return etag if etag and not etag.startswith("W/") else headers.get("Last-Modified")


# a full checkpoint carries its VAE and text encoder; a file without either is a diffusion model alone
_WHOLE = ("first_stage_model.", "vae.", "cond_stage_model.", "conditioner.", "text_encoders.", "text_encoder.")


def diffusion_only(path: Path, name: str | None = None) -> bool:
    """Whether a model file holds a diffusion model alone (no VAE, no text encoder): ComfyUI loads one of those from
    diffusion_models, not as a checkpoint. Sites call many of them checkpoints (Wan, Flux finetunes). Told by the
    tensor names in a .safetensors file's header; a GGUF file always is one. name: the file's name, when path is
    its .part."""
    ext = Path(name or path.name).suffix.lower()
    if ext == ".gguf":
        return True
    if ext not in (".safetensors", ".sft"):
        return False
    from . import model_header
    h = model_header.read(path, name)
    return h is not None and bool(h.shapes) and not any(k.startswith(_WHOLE) for k in h.shapes)


def _placed(d: Download, part: Path, dest: Path) -> Path:
    """Where a finished file goes: a diffusion model alone that was meant for checkpoints goes to diffusion_models
    (the same subfolder), where ComfyUI can load it. Otherwise, or with a file of that name there, where it was meant."""
    parts = d.folder.split("/")
    if parts[0] != "checkpoints" or not diffusion_only(part, dest.name):
        return dest
    moved = _root(d.slot).joinpath("diffusion_models", *parts[1:], dest.name)
    if moved.exists():
        return dest
    moved.parent.mkdir(parents=True, exist_ok=True)
    d.folder = "/".join(["diffusion_models", *parts[1:]])
    return moved


def _into_family(d: Download, at: Path) -> None:
    """A model that arrived directly in a kind's folder (checkpoints/), into its family's folder when its family is
    known (model_folders)."""
    from . import db, model_folders
    kind = d.folder.split("/")
    if len(kind) != 1 or kind[0] not in model_folders.KINDS:
        return
    try:
        rel = model_folders.place(db.connect(), _root(d.slot), kind[0], at.name)
    except Exception:  # noqa: BLE001 - a folder it can't write, the library busy: it stays where it arrived, the download is done
        log.exception("putting %s into its family's folder", at.name)
        return
    if rel:
        d.folder = rel.rsplit("/", 1)[0]


def _download(d: Download, dest: Path, token: str | None) -> None:
    """The file, into <name>.part, then its name once whole. What a stopped download (a restart, a dropped
    connection) left in the .part is kept, and the site is asked for the rest only (a Range request, with If-Range:
    a file changed on the site since comes whole, from the start). A site that says the file's sha256 (Hugging Face)
    has the finished file checked against it; one that does not match is not kept."""
    part = dest.with_name(dest.name + ".part")
    from . import sources
    try:
        dest.parent.mkdir(parents=True, exist_ok=True)
        with _dl_lock:
            if d.state == "paused":  # paused before it started
                raise _Paused
            d.state = "downloading"
        for _ in range(2):  # a second time from the start, when what was kept belongs to another version of the file
            try:
                _fetch_into(d, part, token if token and sources.token_for(d.url) == token else None)
                break
            except _Changed:
                _drop_part(part)
        else:
            raise _Changed
        meta = json.loads(_part_meta(part).read_text()) if _part_meta(part).exists() else {}
        if meta.get("sha256") and hashes.of_file(part) != meta["sha256"]:
            _drop_part(part)
            d.state, d.error = "failed", "The downloaded file does not match the site's checksum. Retry downloads it again."
        else:
            at = _placed(d, part, dest)
            part.replace(at)
            _part_meta(part).unlink(missing_ok=True)
            _into_family(d, at)
            d.state = "done"
    except _Paused:  # what came is kept: Resume asks the site for the rest
        _keep()
        from . import events
        events.emit("download.paused", None, id=d.id, done=d.done, total=d.total)
        return
    except InterruptedError:  # cancelled: nothing of it kept
        _drop_part(part)
    except _Changed:
        _drop_part(part)
        d.state, d.error = "failed", "The file changed on the site while it was downloading. Retry downloads it again."
    except http.client.HTTPException:  # the connection ended before the file did: what came is kept, Retry goes on
        d.state, d.error = "failed", "The download stopped before the file was complete. Retry goes on from where it stopped."
    except urllib.error.HTTPError as e:
        _drop_part(part)
        d.state, d.error = "failed", _refused(d, e.code, e.reason, bool(token), e.headers.get("X-Error-Code", "") if e.headers else "")
    except (urllib.error.URLError, TimeoutError, OSError) as e:  # the site out of reach: what came is kept, Retry goes on
        full = getattr(e, "errno", None) == errno.ENOSPC
        d.state, d.error = "failed", (e.strerror if full and e.strerror.startswith("There is") else "The disk is full. Free some space, then press Retry. The download goes on from where it stopped."
                                      if full else str(getattr(e, "reason", e)))
    _keep()
    if d.state == "done":
        _told(d)
        _engines_look_again()  # before saying so: a page that reads again on the news finds the file listed
    from . import events
    events.emit("download.ended", None, name=d.filename, state=d.state, error=d.error, user=d.user)


def _told(d: Download) -> None:
    """What the file that arrived is, read from it before the page asks (told.py)."""
    from . import db, told
    try:
        told.look(db.connect(), _root(d.slot), f"{d.folder}/{d.filename}")
    except Exception:  # noqa: BLE001 - the library busy: the background worker reads it in a minute
        log.exception("reading what %s is", d.filename)


def _has_room(d: Download, part: Path) -> None:
    """OSError when the disk has no room for the rest of this file and of the others on their way to it. Said before the
    first byte: a download that fills the disk takes the queue and the library with it."""
    dev = os.stat(part.parent).st_dev
    rest = [d, *(x for x in downloads.values() if x is not d and x.state == "downloading" and os.stat(_root(x.slot)).st_dev == dev)]
    need, free = sum(max(0, x.total - x.done) for x in rest), shutil.disk_usage(part.parent).free
    keep = int(prefs.now().comfy.disk.keep_free * 1e9)
    if d.total and free - keep < need:
        also = " with the other downloads" if len(rest) > 1 else ""
        raise OSError(errno.ENOSPC, f"There is not enough disk space. {d.filename} needs {need / 1e9:.1f} GB{also}, and {max(0, free - keep) / 1e9:.1f} GB can be used. "
                                    "Free some space, then press Retry.")


def _fetch_into(d: Download, part: Path, token: str | None) -> None:
    """The file's bytes into part: the rest of them when part holds its start (and the site says it is the same
    file), else all of them."""
    headers = dict(UA) | ({"Authorization": f"Bearer {token}"} if token else {})
    meta_p = _part_meta(part)
    meta = json.loads(meta_p.read_text()) if meta_p.exists() and part.exists() else {}
    have = part.stat().st_size if part.exists() else 0
    if have:
        headers["Range"] = f"bytes={have}-"
        if meta.get("validator"):
            headers["If-Range"] = meta["validator"]
    req = urllib.request.Request(d.url, headers=headers)
    req.seen = {}
    try:
        r = _OPENER.open(req, timeout=60)
    except urllib.error.HTTPError as e:
        if e.code != 416 or not have:
            raise
        # nothing past what is kept: whole only when the site's file is exactly that size (a leftover of another
        # version of the file can be bigger); otherwise fetched again from the start
        total = re.fullmatch(r"bytes \*/(\d+)", e.headers.get("Content-Range", "") or "")
        if total and int(total.group(1)) == have:
            d.done = d.total = have
            return
        raise _Changed from None
    with r:
        going_on = bool(have) and r.status == 206  # a 200: the whole file (Range ignored, or the file changed: If-Range)
        d.done = have if going_on else 0
        size = r.headers.get("content-length")
        d.total = int(size) + d.done if size else 0
        if not going_on:  # a new start: what this file is, for a resume and for the check at the end
            meta = {"validator": _validator(r.headers), "sha256": req.seen.get("sha256")}
            meta_p.write_text(json.dumps(meta))
        _has_room(d, part)
        said = 0.0
        with open(part, "ab" if going_on else "wb") as f:
            while True:
                if d.state == "cancelled":
                    raise InterruptedError
                if d.state == "paused":
                    raise _Paused
                chunk = r.read(1 << 20)
                if not chunk:
                    break
                f.write(chunk)
                d.done += len(chunk)
                if time.monotonic() - said >= 1:  # how far it is, to the pages that show it (about once a second)
                    said = time.monotonic()
                    from . import events
                    events.emit("download.progress", None, id=d.id, done=d.done, total=d.total)  # numbers only: a list without it ignores it
    if d.total and d.done != d.total:
        raise http.client.IncompleteRead(b"", d.total - d.done)


def _engines_look_again() -> None:
    """What the engines said about their model lists is not given again: the next look sees a file that just came."""
    from . import context, engines
    for eng in (engines.machine.all if engines.machine else []):
        eng.client.drop()
    context.comfy_client.drop()


def _gated_page(url: str) -> str | None:
    """A Hugging Face file's model page (where its license is accepted): https://huggingface.co/<owner>/<repo>."""
    m = re.match(r"https://huggingface\.co/(?!datasets/|spaces/)([^/]+/[^/]+)/resolve/", url)
    return f"https://huggingface.co/{m.group(1)}" if m else None


def _refused(d: Download, code: int, reason: str, had_key: bool, error_code: str = "") -> str:
    """Why a site refused a download, in a sentence; a refusal for want of a key also names the setting it goes in.
    error_code: what the site said of it (Hugging Face's X-Error-Code: GatedRepo, a model whose license must be
    accepted first)."""
    from . import sources
    page = _gated_page(d.url)
    if code in (401, 403) and page and error_code == "GatedRepo":
        d.key_page = page
        return ("This model asks you to accept its license first. Accept it on the model's page with the Hugging Face account "
                "of your API key, then press Retry once access is granted.")
    s = sources.keyed(d.url)
    if code in (401, 403) and s:
        d.key, d.site = s.token, s.label.split(" (")[0]
        d.key_page = getattr(s, "key_page", "") or next((x.key_page for x in sources.ALL if x.token == s.token and x.key_page), None)
        if not had_key:
            return f"{s.label} asks for an API key to download this file."
        return (f"{s.label} refused the API key in Settings. The key may be wrong or expired." if code == 401
                else f"{s.label} refused the download with this API key. The file may need early access or a paid membership.")
    if code == 404:
        return "The file is no longer on the site."
    return f"The site answered {code} {reason}."


def downloads_of() -> list[Download]:
    """The downloads the request may see and cancel, newest first: root every one, a user their own."""
    from . import users
    w = users.current()
    return sorted((d for d in downloads.values() if w is None or w.root or d.user == w.user["id"]), key=lambda d: -d.started)


def cancel_download(did: str) -> None:
    """A download on its way stops; one that ended leaves the list. A failed one removed is given up: what it had
    fetched (its .part, kept for Retry) is deleted too."""
    d = downloads.get(did)
    if d is None:
        raise ManagerError("That download no longer exists.")
    if d.state in GOING:
        d.state = "cancelled"
    elif d.state == "paused":  # nothing is writing to it: given up at once, with what it had fetched
        with _dl_lock:
            downloads.pop(did, None)
        _drop_part(_root(d.slot).joinpath(*d.folder.split("/"), d.filename + ".part"))
        _keep()
    else:
        with _dl_lock:
            downloads.pop(did, None)
        if d.state == "failed":
            _drop_part(_root(d.slot).joinpath(*d.folder.split("/"), d.filename + ".part"))


def _partials() -> list[tuple[Path, dict]]:
    busy = {(x.folder, x.filename) for x in list(downloads.values()) if x.state in HELD}
    out = []
    for root in _roots():
        for p in sorted(root.rglob("*.part")) if root.is_dir() else []:
            folder, name = p.parent.relative_to(root).as_posix(), p.name[:-len(".part")]
            if p.is_file() and (folder, name) not in busy:
                out.append((root, {"folder": folder, "name": name, "size": p.stat().st_size}))
    return out


def partials() -> list[dict]:
    """Downloads that stopped and were never finished: the .part files in the main model folders that no download
    on its way is writing. Each by its folder, name and size."""
    return [f for _root_, f in _partials()]


def delete_partials() -> int:
    """Every unfinished download's file deleted (not one on its way): how many."""
    gone = _partials()
    for root, f in gone:
        _drop_part(root.joinpath(*f["folder"].split("/"), f["name"] + ".part"))
    return len(gone)


def pause_download(did: str) -> None:
    """A download on its way stops where it is: what it fetched is kept, and stays kept through a restart."""
    d = downloads.get(did)
    if d is None:
        raise ManagerError("That download no longer exists.")
    with _dl_lock:
        if d.state not in GOING:
            raise ManagerError("Only a download on its way can be paused.")
        d.state = "paused"  # the download's own thread stops at its next part of the file, and says so
    _keep()


def resume_download(did: str, token: str | None) -> Download:
    """A paused download goes on from what it fetched, in its place."""
    d = downloads.get(did)
    if d is None:
        raise ManagerError("That download no longer exists.")
    if d.state != "paused":
        raise ManagerError("Only a paused download can be resumed.")
    with _dl_lock:
        downloads.pop(did, None)
    try:
        new = start_download(d.url, d.folder, d.filename, token, user=d.user, slot=d.slot)
    except ManagerError:
        with _dl_lock:
            downloads[did] = d  # not started: it stays paused
        raise
    new.started, new.user = d.started, d.user  # the same download, where it was in the list, still its starter's
    return new


def retry_download(did: str, token: str | None) -> Download:
    """A download that failed or was cancelled, started again (with the key in Settings now) in its place."""
    d = downloads.get(did)
    if d is None:
        raise ManagerError("That download no longer exists.")
    if d.state not in ("failed", "cancelled"):
        raise ManagerError("Only a failed or cancelled download can be tried again.")
    with _dl_lock:
        downloads.pop(did, None)
    try:
        return start_download(d.url, d.folder, d.filename, token, slot=d.slot)
    except ManagerError:
        with _dl_lock:
            downloads[did] = d  # not started: it stays as it was
        raise
