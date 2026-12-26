"""The builder (see Dockerfile): POST /build rebuilds the engine's image from its config (DATA_DIR/engine:
comfyui.txt, packs.txt) and restarts it; GET /status says how that went, with its log. One task at a time.
What a successful build used is copied to DATA_DIR/engine/built/: what the engine runs now.

POST /engine/start|stop|restart does that to the engine. GET /remote says whether other devices can reach the page;
POST /remote {on} changes it (./shelf remote on|off: WEB_HOST, and the page restarted). GET /tailscale says how
the page's Tailscale node is (off, signing in, running at an address); POST /tailscale {on} starts or stops it.
GET /hadm says whether HADM's container runs (Inspect's checker); POST /hadm {on} builds and starts it, or stops it.

It also brings in a ComfyUI install (the Manager's Import): GET /import?folder= says what that would do, POST /import
does it. Both run ./shelf import on this machine itself (in a container that sees its whole disk, as you), so paths
are yours and models are hard-linked where they can be."""
import hmac
import json
import os
import re
import shutil
import subprocess
import threading
import time
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

PORT = int(os.environ.get("PORT", "8866"))
# the key the API sends (app/shelf_token.py): any user or program on this machine reaches this port, and the builder
# runs Docker (root on this machine). Unset (tests): nothing asked
TOKEN = os.environ.get("SHELF_TOKEN", "")
CONFIG = Path(os.environ["ENGINE_CONFIG"])
state = {"running": False, "ok": None, "started": None, "finished": None, "step": None, "task": None}
log: list[str] = []
lock = threading.Lock()


# compose reads its settings from .env: this container's own variables (PORT...) must not stand in for them
ENV = {k: v for k, v in os.environ.items() if k in ("PATH", "HOME", "DOCKER_HOST", "DOCKER_CONFIG")}


def run(*cmd: str) -> bool:
    return stream(["docker", "compose", *cmd])


def stream(cmd: list[str]) -> bool:
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1, env=ENV)
    for line in p.stdout:
        with lock:
            log.append(line.rstrip("\n"))
            del log[:-2000]
    return p.wait() == 0


def engines() -> list[str]:
    """Every engine's service: engine, and engine-2, engine-3... on a machine with an engine for each card (./shelf
    writes them). They are one image: built once, then each started."""
    try:
        out = subprocess.run(["docker", "compose", "config", "--services"], capture_output=True, text=True, env=ENV, timeout=60).stdout
    except (OSError, subprocess.SubprocessError):
        out = ""
    more = sorted((s for s in out.split() if re.fullmatch(r"engine-\d+", s)), key=lambda s: int(s.split("-")[1]))
    return ["engine", *more]


SHARED = "engine-all"  # the engine that sees every card (Speed): ./shelf writes it under a profile, so it starts only when asked


SIDE = re.compile(r"side-(\d+)-(\d+)")  # the small engines beside each card's (./shelf: side-CARD-NUMBER, under the profile "side")


def sides() -> list[str]:
    """Every side engine ./shelf wrote for this machine."""
    try:
        out = subprocess.run(["docker", "compose", "--profile", "side", "config", "--services"], capture_output=True, text=True, env=ENV, timeout=60).stdout
    except (OSError, subprocess.SubprocessError):
        out = ""
    return sorted((s for s in out.split() if SIDE.fullmatch(s)), key=lambda s: tuple(int(x) for x in SIDE.fullmatch(s).groups()))


def sides_running() -> list[str]:
    p = subprocess.run(["docker", "ps", "--format", "{{.Names}}", "--filter", "name=comfyshelf-side-"], capture_output=True, text=True, env=ENV)
    return [n.removeprefix("comfyshelf-") for n in p.stdout.split() if SIDE.fullmatch(n.removeprefix("comfyshelf-"))]


def side(cards: dict[int, int]) -> None:
    """As many side engines running on each card (from 1) as asked (their first ones), the rest stopped."""
    try:
        state["step"] = "starting"
        every = sides()
        want = [s for s in every if int(SIDE.fullmatch(s)[2]) <= cards.get(int(SIDE.fullmatch(s)[1]), 0)]
        rest = [s for s in sides_running() if s not in want]
        ok = run("--profile", "side", "up", "-d", "--no-deps", *want) if want else True
        if rest:
            ok = run("--profile", "side", "stop", *rest) and ok
        state["ok"] = ok
    except Exception as e:  # noqa: BLE001
        log.append(f"builder: {e}")
        state["ok"] = False
    finally:
        state.update(running=False, finished=time.time(), step=None)


def shared_runs() -> bool:
    p = subprocess.run(["docker", "inspect", "-f", "{{.State.Running}}", "comfyshelf-engine-all"], capture_output=True, text=True, env=ENV)
    return p.stdout.strip() == "true"


def docker_time(text: str) -> float | None:
    """A time as Docker says it (2026-12-20T14:05:03.123456789Z: nanoseconds, in UTC), in seconds; None if it is not one."""
    m = re.fullmatch(r"(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)(?:\.(\d+))?(Z|[+-]\d\d:\d\d)", text.strip())
    if not m:
        return None
    zone = "+00:00" if m[3] == "Z" else m[3]
    return datetime.fromisoformat(m[1] + zone).timestamp() + float("0." + (m[2] or "0"))


def rebuilt_since(when: float | None) -> bool:
    """Whether the engine's container was made after `when`: built and started again since, from the terminal."""
    if not when or NATIVE:
        return False
    p = subprocess.run(["docker", "inspect", "-f", "{{.Created}}", "comfyshelf-engine"], capture_output=True, text=True, env=ENV)
    made = docker_time(p.stdout)
    return made is not None and made > when


NATIVE = os.environ.get("NATIVE_ENGINE") == "1"  # a Mac: the engine is a program there (engine/native.sh), run through ./shelf engine


def build() -> None:
    try:
        state["step"] = "building"
        if NATIVE:  # built beside the one in use, then put in its place and restarted (./shelf engine build)
            ok = stream(on_host("engine", "build"))
            state["ok"] = ok
            return
        ok = run("--progress", "plain", "build", "engine")
        if ok:
            state["step"] = "restarting"
            again, side_on = shared_runs(), sides_running()
            ok = run("up", "-d", "--no-deps", *engines())
            if ok and again:  # it was running: the new build for it too
                ok = run("--profile", "speed", "up", "-d", "--no-deps", SHARED)
            if ok and side_on:  # so were these
                ok = run("--profile", "side", "up", "-d", "--no-deps", *side_on)
        if ok:
            built = CONFIG / "built"
            built.mkdir(exist_ok=True)
            for f in ("comfyui.txt", "packs.txt"):
                shutil.copyfile(CONFIG / f, built / f)
        state["ok"] = ok
    except Exception as e:  # noqa: BLE001
        log.append(f"builder: {e}")
        state["ok"] = False
    finally:
        state.update(running=False, finished=time.time(), step=None)
        (CONFIG / "build.log").write_text("\n".join(log) + "\n")


# ./shelf on this machine: a container of this image that sees the whole disk at /host and changes into it as you. It is on
# the machine's own network: from there on, names are looked up as the machine does (its resolv.conf), and on most Linux
# systems that asks a service at 127.0.0.53, which a network of Docker's does not have: git found no updates
SHELL = 'h=$(getent passwd "$(id -u)" 2>/dev/null | cut -d: -f6); export HOME="${h:-/tmp}"; cd "$1" && shift && ./shelf "$@"'


def on_host(*args: str, env: dict[str, str] | None = None) -> list[str]:
    if os.environ.get("AGENT_URL"):  # Docker Desktop: its "host" is its own virtual machine; ./shelf runs through the helper on the computer
        return ["python3", "/opt/to_host.py", *(f"{k}={v}" for k, v in (env or {}).items()), "--", *args]
    e = [x for k, v in (env or {}).items() for x in ("-e", f"{k}={v}")]
    user = f"{os.environ.get('PUID', '1000')}:{os.environ.get('PGID', '1000')}"
    return ["docker", "run", "--rm", "--network", "host", "-v", "/:/host", *e, "--entrypoint", "chroot", os.environ.get("BUILDER_IMAGE", "comfyshelf-builder:latest"),
            f"--userspec={user}", f"--groups={os.environ.get('DOCKER_GID', '0')}", "/host", "/bin/sh", "-c", SHELL, "sh", os.getcwd(), *args]


ENGINE = {"start": ("up", "-d", "--no-deps"), "stop": ("stop",), "restart": ("restart",)}


def engine(action: str, only: str | None = None) -> None:
    """The engines started, stopped or restarted: every one (the Manager's buttons), or only one card's."""
    try:
        state["step"] = {"start": "starting", "stop": "stopping", "restart": "restarting"}[action]
        if NATIVE:
            state["ok"] = stream(on_host("engine", action))
            return
        state["ok"] = run(*(["--profile", "speed"] if only == SHARED else []), *ENGINE[action], *([only] if only else engines()))
    except Exception as e:  # noqa: BLE001
        log.append(f"builder: {e}")
        state["ok"] = False
    finally:
        state.update(running=False, finished=time.time(), step=None)


def env_value(key: str) -> str:
    m = re.search(rf"^{key}=(.*)$", Path(".env").read_text() if Path(".env").exists() else "", re.M)
    return m.group(1).strip() if m else ""


def lan_address() -> str:
    """This machine's address on its network: the one its traffic leaves from (nothing is sent to find it).
    Its name only when there is no network: other devices seldom know a machine by name. Docker Desktop: the
    computer's, as ./shelf found it there (this container's network is Docker's own)."""
    if os.environ.get("LAN_ADDRESS"):
        return os.environ["LAN_ADDRESS"]
    import socket
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("192.0.2.1", 9))  # a documentation address: picks the route, sends nothing
            ip = s.getsockname()[0]
        if ip and not ip.startswith("127."):
            return ip
    except OSError:
        pass
    return socket.gethostname()


def remote_state() -> dict:
    """Whether other devices can reach the page (WEB_HOST), and how: this machine's address and the page's port."""
    on = env_value("WEB_HOST") == "0.0.0.0"
    return {"on": on, "address": f"http://{lan_address()}:{env_value('PORT') or '8865'}" if on else None}


def set_remote(on: bool) -> None:
    try:
        state["step"] = "opening" if on else "closing"
        state["ok"] = stream(on_host("remote", "on" if on else "off"))
    except Exception as e:  # noqa: BLE001
        log.append(f"builder: {e}")
        state["ok"] = False
    finally:
        state.update(running=False, finished=time.time(), step=None)


def tailscale_state() -> dict:
    """Tailscale's node for the page (./shelf tailscale): off, starting, login (with the link to sign in), no-https
    (HTTPS certificates off for the tailnet), or running (with the page's address)."""
    p = subprocess.run(["docker", "inspect", "-f", "{{.State.Running}}", "comfyshelf-tailscale"], capture_output=True, text=True, env=ENV)
    if p.stdout.strip() != "true":
        return {"state": "off"}
    p = subprocess.run(["docker", "exec", "comfyshelf-tailscale", "tailscale", "--socket=/tmp/tailscaled.sock", "status", "--json"],
                       capture_output=True, text=True, timeout=20, env=ENV)
    try:
        j = json.loads(p.stdout)
    except ValueError:
        return {"state": "starting"}
    st = j.get("BackendState")
    if st == "NeedsLogin" and j.get("AuthURL"):
        return {"state": "login", "login": j["AuthURL"]}
    if st == "Running":
        names = j.get("CertDomains") or []
        return {"state": "running", "address": f"https://{names[0]}"} if names else {"state": "no-https"}
    return {"state": "starting"}


def set_tailscale(on: bool) -> None:
    try:
        state["step"] = "starting Tailscale" if on else "stopping Tailscale"
        state["ok"] = stream(on_host("tailscale", "on" if on else "off"))
    except Exception as e:  # noqa: BLE001
        log.append(f"builder: {e}")
        state["ok"] = False
    finally:
        state.update(running=False, finished=time.time(), step=None)


def cards() -> list[dict]:
    """Every card of the machine that can have an engine, and whether it has one (./shelf cards --list)."""
    p = subprocess.run(on_host("cards", "--list"), capture_output=True, text=True, timeout=120, env=ENV)
    out = []
    for line in p.stdout.splitlines():
        m = re.fullmatch(r"(\d+) (used|unused) (\S+)", line.strip())
        if m:
            out.append({"n": int(m.group(1)), "used": m.group(2) == "used", "device": m.group(3)})
    return out


def set_cards(want) -> None:
    """Which cards have an engine (./shelf cards): the engines are made as that says, and the app starts again with them."""
    try:
        state["step"] = "changing the cards"
        state["ok"] = stream(on_host("cards", *(["all"] if want == "all" else [str(x) for x in want])))
    except Exception as e:  # noqa: BLE001
        log.append(f"builder: {e}")
        state["ok"] = False
    finally:
        state.update(running=False, finished=time.time(), step=None)


def set_folder(slot: int, folder: str, role: str) -> None:
    """Model folder 2 or 3 (./shelf folder N FOLDER ROLE, or off when empty): checked, marked, mounted into the API
    and the engines, which start again with it."""
    try:
        state["step"] = f"setting model folder {slot}"
        state["ok"] = stream(on_host("folder", str(slot), folder or "off", *([role] if folder else [])))
    except Exception as e:  # noqa: BLE001
        log.append(f"builder: {e}")
        state["ok"] = False
    finally:
        state.update(running=False, finished=time.time(), step=None)


def set_output(folder: str) -> None:
    """The output folder (./shelf output FOLDER, or off when empty): its files moved there, checked, marked, mounted
    into the API and the editor, which start again with it."""
    try:
        state["step"] = "moving the output folder"
        state["ok"] = stream(on_host("output", folder or "off"))
    except Exception as e:  # noqa: BLE001
        log.append(f"builder: {e}")
        state["ok"] = False
    finally:
        state.update(running=False, finished=time.time(), step=None)


def update_state() -> dict:
    """What ./shelf update would bring (./shelf update --check): {at, date, behind, changes}, or {error}."""
    try:
        p = subprocess.run(on_host("update", "--check"), capture_output=True, text=True, timeout=90, env=ENV)
    except subprocess.TimeoutExpired:
        return {"error": "Looking for ComfyShelf updates took too long. Try again."}
    out: dict = {"at": None, "date": None, "behind": 0, "changes": []}
    for line in p.stdout.splitlines():
        what, _, rest = line.partition(" ")
        if what == "at":
            out["at"], _, out["date"] = rest.partition(" ")
        elif what == "behind" and rest.isdigit():
            out["behind"] = int(rest)
        elif what == "new":
            out["changes"].append(rest)
    if p.returncode or not out["at"]:
        said = [x for x in (p.stderr + p.stdout).splitlines() if x.strip()]
        return {"error": said[-1] if said else "ComfyShelf could not look for its updates."}
    return out


def update() -> None:
    """ComfyShelf updated (./shelf update -d): the new version fetched, built and started. It runs on the machine, in a
    container of its own, so it goes on when this one is replaced by its new version."""
    try:
        state["step"] = "updating ComfyShelf"
        state["ok"] = stream(on_host("update", "-d"))
    except Exception as e:  # noqa: BLE001
        log.append(f"builder: {e}")
        state["ok"] = False
    finally:
        state.update(running=False, finished=time.time(), step=None)


def set_extensions() -> None:
    """The containers of extensions brought in line with those installed and on (./shelf extensions)."""
    try:
        state["step"] = "setting up containers"
        state["ok"] = stream(on_host("extensions"))
    except Exception as e:  # noqa: BLE001
        log.append(f"builder: {e}")
        state["ok"] = False
    finally:
        state.update(running=False, finished=time.time(), step=None)


def hadm_state() -> dict:
    """HADM's container (./shelf hadm): on or off."""
    p = subprocess.run(["docker", "inspect", "-f", "{{.State.Running}}", "comfyshelf-hadm"], capture_output=True, text=True, env=ENV)
    return {"state": "on" if p.stdout.strip() == "true" else "off"}


def set_hadm(on: bool) -> None:
    try:
        state["step"] = "building HADM" if on else "stopping HADM"
        state["ok"] = stream(on_host("hadm", "on" if on else "off"))
    except Exception as e:  # noqa: BLE001
        log.append(f"builder: {e}")
        state["ok"] = False
    finally:
        state.update(running=False, finished=time.time(), step=None)


def folder_ok(f: str) -> bool:
    return f.startswith("/") and "\0" not in f and "\n" not in f and not re.search(r"(^|/)\.\.(/|$)", f)


def check(folder: str) -> dict:
    p = subprocess.run(on_host("import", "--check", folder), capture_output=True, text=True, timeout=600, env=ENV)
    out = dict(line.split("=", 1) for line in p.stdout.splitlines() if "=" in line and not line.startswith(" "))
    if p.returncode or "comfyui" not in out:
        return {"error": (p.stderr.strip().splitlines() or [f"./shelf answered {p.returncode}"])[-1]}
    return out


def bring_in(folder: str) -> None:
    try:
        state["step"] = "importing"
        state["ok"] = stream(on_host("import", folder))
    except Exception as e:  # noqa: BLE001
        log.append(f"builder: {e}")
        state["ok"] = False
    finally:
        state.update(running=False, finished=time.time(), step=None)


LOCAL_HOSTS = {f"127.0.0.1:{PORT}", f"localhost:{PORT}", f"[::1]:{PORT}"}


class Handler(BaseHTTPRequestHandler):
    def _from_a_page(self) -> bool:
        """A request a web page made (any site, in a browser on this machine), or one sent to another name of this
        address (DNS rebinding): refused. Only the API and ./shelf talk to the builder, and they send neither an
        Origin nor a browser's Sec-Fetch-Site, to 127.0.0.1."""
        site = self.headers.get("sec-fetch-site")
        return bool(self.headers.get("origin")) or (site is not None and site != "none") or (self.headers.get("host") or "") not in LOCAL_HOSTS

    def _refused(self) -> bool:
        """Answered with an error when the request is not the app's: from a web page, or without the key."""
        if self._from_a_page():
            self._json(403, {"error": "Only the app talks to the builder."})
            return True
        if TOKEN and not hmac.compare_digest(self.headers.get("x-shelf-token") or "", TOKEN):
            self._json(401, {"error": "Only the app talks to the builder."})
            return True
        return False

    def _json(self, code: int, body: dict) -> None:
        data = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self._refused():
            return
        url = urlsplit(self.path)
        if url.path == "/import/find":
            p = subprocess.run(on_host("import", "--find"), capture_output=True, text=True, timeout=300, env=ENV)
            return self._json(200, {"folders": [f for f in p.stdout.splitlines() if f.startswith("/")]})
        if url.path == "/import":
            folder = (parse_qs(url.query).get("folder") or [""])[0]
            if not folder_ok(folder):
                return self._json(400, {"error": "the folder's full path, like /home/you/ComfyUI"})
            return self._json(200, check(folder))
        if url.path == "/remote":
            return self._json(200, remote_state())
        if url.path == "/tailscale":
            return self._json(200, tailscale_state())
        if url.path == "/hadm":
            return self._json(200, hadm_state())
        if url.path == "/update":
            return self._json(200, update_state())
        if url.path == "/cards":
            return self._json(200, {"cards": cards()})
        if url.path != "/status":
            return self._json(404, {"error": "not found"})
        with lock:
            now = dict(state)
        if now["task"] == "build" and now["ok"] is False and rebuilt_since(now["finished"]):
            now["ok"] = None  # built since from the terminal (./shelf up, ./shelf update): that failure is over
        with lock:
            return self._json(200, {**now, "log": log[-300:]})

    def _start(self, task: str, fn, *args) -> None:
        with lock:
            if state["running"]:
                return self._json(409, {"error": f"busy: {state['task']}"})
            log.clear()
            state.update(running=True, ok=None, started=time.time(), finished=None, step="starting", task=task)
        threading.Thread(target=fn, args=args, daemon=True).start()
        return self._json(202, {"started": True})

    def do_POST(self):
        if self._refused():
            return
        if self.path == "/build":
            return self._start("build", build)
        if self.path.startswith("/engine/"):
            url = urlsplit(self.path)
            action = url.path.rsplit("/", 1)[1]
            only = (parse_qs(url.query).get("service") or [None])[0]
            if action not in ENGINE:
                return self._json(404, {"error": "start, stop or restart"})
            if only and only != SHARED and only not in engines():
                return self._json(404, {"error": "This machine has no such engine."})
            return self._start("engine", engine, action, only)
        if self.path == "/side":
            n = int(self.headers.get("content-length") or 0)
            try:
                body = json.loads(self.rfile.read(n) or b"{}")
                cards = ({int(k): int(v) for k, v in body["cards"].items()} if "cards" in body
                         else {k: int(body["per_card"]) for k in {int(SIDE.fullmatch(s)[1]) for s in sides()}})
            except (ValueError, TypeError, KeyError, AttributeError):
                cards = {0: -1}
            if not all(0 <= v <= 64 for v in cards.values()):
                return self._json(400, {"error": "cards: how many side engines each card runs, by card number"})
            return self._start("side", side, cards)
        if self.path == "/folder":
            n = int(self.headers.get("content-length") or 0)
            try:
                body = json.loads(self.rfile.read(n) or b"{}")
            except ValueError:
                body = {}
            slot, folder, role = body.get("slot"), body.get("folder"), body.get("role") or "main"
            if slot not in (2, 3) or role not in ("main", "archive", "backup") or not isinstance(folder, str) \
                    or (folder and not folder.startswith("/")) or "\n" in folder:
                return self._json(400, {"error": '{slot: 2 or 3, folder: "/absolute/path" or "" for none, role: main, archive or backup}'})
            return self._start("folder", set_folder, slot, folder, role)
        if self.path == "/update":
            return self._start("update", update)
        if self.path == "/extensions":
            return self._start("extensions", set_extensions)
        if self.path == "/output":
            n = int(self.headers.get("content-length") or 0)
            try:
                folder = json.loads(self.rfile.read(n) or b"{}").get("folder")
            except ValueError:
                folder = None
            if not isinstance(folder, str) or (folder and not folder.startswith("/")) or "\n" in folder:
                return self._json(400, {"error": '{folder: "/absolute/path" or "" for inside ComfyShelf\'s data}'})
            return self._start("output", set_output, folder)
        if self.path == "/cards":
            n = int(self.headers.get("content-length") or 0)
            try:
                want = json.loads(self.rfile.read(n) or b"{}").get("cards")
            except ValueError:
                want = 0
            if want != "all" and not (isinstance(want, list) and want and all(isinstance(x, int) and not isinstance(x, bool) and x > 0 for x in want)):
                return self._json(400, {"error": '{cards: "all"} or {cards: [1, 2]}'})
            return self._start("cards", set_cards, want)
        if self.path == "/remote":
            n = int(self.headers.get("content-length") or 0)
            try:
                on = bool(json.loads(self.rfile.read(n) or b"{}").get("on"))
            except ValueError:
                return self._json(400, {"error": "{on: true|false}"})
            return self._start("remote", set_remote, on)
        if self.path == "/tailscale":
            n = int(self.headers.get("content-length") or 0)
            try:
                on = bool(json.loads(self.rfile.read(n) or b"{}").get("on"))
            except ValueError:
                return self._json(400, {"error": "{on: true|false}"})
            return self._start("tailscale", set_tailscale, on)
        if self.path == "/hadm":
            n = int(self.headers.get("content-length") or 0)
            try:
                on = bool(json.loads(self.rfile.read(n) or b"{}").get("on"))
            except ValueError:
                return self._json(400, {"error": "{on: true|false}"})
            return self._start("hadm", set_hadm, on)
        if self.path == "/import":
            n = int(self.headers.get("content-length") or 0)
            try:
                body = json.loads(self.rfile.read(n) or b"{}")
            except ValueError:
                body = {}
            folder = str(body.get("folder") or "")
            if not folder_ok(folder):
                return self._json(400, {"error": "the folder's full path, like /home/you/ComfyUI"})
            return self._start("import", bring_in, folder)
        return self._json(404, {"error": "not found"})

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
