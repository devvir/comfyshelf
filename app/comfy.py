"""Minimal ComfyUI HTTP client (standard library only).

Endpoints used: GET /object_info/<Node>, POST /prompt, GET /queue, GET /history/<prompt_id>, POST /upload/image.
"""
from __future__ import annotations

import copy
import gzip
import json
import os
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
import zlib
from collections.abc import Callable, Iterable
from pathlib import Path
from . import shelf_token, whole

def _every(keep: Path) -> Path:
    """Where every node's definition is kept between runs, beside the keep file (large: packed, and written only
    when it changed)."""
    return keep.with_name(keep.stem + "-all.json.gz")


def _load(keep: Path | None) -> dict:
    """What the engine said before this run: each node asked for, and every node's definition. With them a window
    that reads a workflow opens whatever the engine is doing, from the first request after ComfyShelf starts."""
    try:
        said = json.loads(keep.read_text()) if keep else {}
        said = said if isinstance(said, dict) else {}
    except (OSError, ValueError):
        said = {}
    try:
        every = json.loads(gzip.decompress(_every(keep).read_bytes())) if keep else None
        if isinstance(every, dict) and every:
            said[EVERY_NODE] = every
    except (OSError, ValueError, EOFError):
        pass
    return said


class ComfyError(Exception):
    """starting: the engine's machine answers but nothing listens yet (connection refused): ComfyUI is starting up,
    not down. The page shows a wait instead of an error."""

    def __init__(self, msg: str, starting: bool = False):
        super().__init__(msg)
        self.starting = starting


def _unreachable(url: str, e: Exception) -> "ComfyError":
    reason = getattr(e, "reason", e)
    return ComfyError(f"ComfyUI is not reachable at {url}.", starting=isinstance(reason, ConnectionRefusedError))


# model file inputs -> ComfyUI's models folders (the newer name and the old one)
MODEL_FOLDERS = {"ckpt_name": ("checkpoints",), "unet_name": ("diffusion_models", "unet"), "lora_name": ("loras",),
                 "vae_name": ("vae",), **{k: ("text_encoders", "clip") for k in ("clip_name", "clip_name1", "clip_name2", "clip_name3", "clip_name4")}}




NODE = "/object_info/"  # a node's own definition (its lists of models, samplers...): what is kept across restarts
EVERY_NODE = "/object_info"  # every node's: kept across restarts too, in a file of its own (_every: it is large)
STALE_S = 1800  # how old a kept answer may be and still be given while a new one is fetched
PATIENT_S = 120  # how long an answer nobody waits for may take (a refresh behind the scenes)
SILENT_S = 30  # how long an engine that did not answer what it offers is not waited for again: the kept answer is given


class Client:
    _seen: dict | None = None  # a view from known(): every answer it gave, as it gave it
    missed: frozenset | set = frozenset()  # a view from known(): what it was asked and the engine never said
    _needed: frozenset | set = frozenset()  # a view from known(): what it asks for now when never said

    def __init__(self, url: str, timeout: float = 8.0, client_id: str | None = None, models_dir: Path | None = None,
                 keep: Path | None = None):
        self.url = url.rstrip("/")
        self.models_dir = models_dir  # to leave out empty placeholder files (a note that a model was tried and deleted)
        # tasks queued with this id send their progress and previews to the websocket with the same id
        self.client_id = client_id or "comfyshelf-" + uuid.uuid4().hex[:8]
        self.timeout = timeout
        self._cache: dict[str, tuple[float, object]] = {}
        self._refreshing: set[str] = set()
        self._silent_at = 0.0  # when it last did not answer what it offers (get)
        self._owed = False  # someone asked for every node now and was given the kept answer (_refresh)
        # what the engine said about its nodes before this run of ComfyShelf, or before the engine restarted: given by
        # views (known()) until the engine says it again, so New task never waits on an engine that is starting
        self._keep, self._saving = keep, {"due": False}
        self._before: dict[str, object] = _load(keep)

    def set_url(self, url: str) -> None:
        """Another ComfyUI (the setting changed): nothing cached from the old one."""
        self.url = url.rstrip("/")
        self._cache.clear()
        self._before.clear()

    def restarting(self) -> None:
        """The engine went away (the monitor lost it): the one that comes back may offer other nodes and models, so
        nothing kept from before is given as current. Views (known()) still give it until the engine answers again."""
        self._before.update({p: v for p, (_, v) in self._cache.items() if p.startswith(NODE) or p == EVERY_NODE})
        self._cache.clear()

    def drop(self) -> None:
        """What the engine offers changed under it (a model deleted): nothing it said before is given again."""
        self._cache.clear()
        self._before.clear()

    def again(self, changed=None) -> None:
        """The engine answers again after a build or a restart: what it offers may be other than what is kept (a node
        added to its image, a pack installed). Every node is asked for anew, with patience, on a thread of its own;
        what was kept about single nodes goes once the new answer is in, and changed() is called when it differs. Until
        then the kept answer is still given: a request never waits for this."""
        def run():
            try:
                new = self._ask(EVERY_NODE, timeout=PATIENT_S)
            except ComfyError:
                return  # not answering after all: what is kept stays
            old = self._cache.get(EVERY_NODE, (0.0, self._before.get(EVERY_NODE)))[1]
            for kept in (self._cache, self._before):
                for p in [p for p in list(kept) if p.startswith(NODE)]:
                    kept.pop(p, None)
            self._store(EVERY_NODE, new)
            if changed and new != old:
                changed()
        threading.Thread(target=run, name="comfy-again", daemon=True).start()

    def _store(self, path: str, v) -> None:
        """An answer kept; a node's definition also written to the keep file (a second later, once for a burst)."""
        self._cache[path] = (time.time(), v)
        if self._keep and path == EVERY_NODE and v:
            threading.Thread(target=self._save_every, args=(v,), daemon=True, name="keep-nodes").start()
        if not self._keep or not path.startswith(NODE) or self._saving["due"]:
            return
        self._saving["due"] = True

        def save():
            self._saving["due"] = False
            said = {**{p: v for p, v in self._before.items() if p != EVERY_NODE}, **{p: v for p, (_, v) in list(self._cache.items()) if p.startswith(NODE)}}
            try:
                whole.write(self._keep, json.dumps(said))
            except OSError:
                pass  # not kept: the next run asks the engine, as it would have anyway
        threading.Timer(1.0, save).start()

    def _save_every(self, v: dict) -> None:
        """Every node's definition written to its file, when it is not what the file already holds."""
        try:
            raw = json.dumps(v, sort_keys=True).encode()
            mark = (len(raw), zlib.crc32(raw))
            if self._saving.get("every") == mark:
                return
            self._saving["every"] = mark
            f = _every(self._keep)
            whole.write(f, gzip.compress(raw, 3))
        except (OSError, TypeError, ValueError):
            pass  # not kept: the next run asks the engine, as it would have anyway

    # the machine's other engines (engines.Engines says which): the same ComfyUI, nodes and model folders
    others: Callable[[], Iterable["Client"]] = staticmethod(lambda: ())

    def _ask(self, path: str, timeout: float | None = None):
        """GET, for what ComfyUI offers. What its nodes are (/object_info) is the same on every engine of the
        machine: when this one does not answer (busy loading a model, swapped out, restarting), another one is
        asked, rather than the window that needs it failing. Only when none answers is this one's silence said."""
        offered = path.startswith("/object_info")
        if offered and time.time() - self._silent_at < SILENT_S:  # just found silent: the others first, not 8 seconds of this one again
            for other in self.others():
                try:
                    return other._req("GET", path, timeout=timeout)
                except ComfyError:
                    continue
        try:
            return self._req("GET", path, timeout=timeout)
        except ComfyError as e:
            if not offered or str(e).startswith("ComfyUI answered"):
                raise
            self._silent_at = time.time()
            for other in self.others():
                try:
                    return other._req("GET", path, timeout=timeout)
                except ComfyError:
                    continue
            raise

    def _req(self, method: str, path: str, body: dict | None = None, timeout: float | None = None):
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(self.url + path, data=data, method=method, headers={"content-type": "application/json", **shelf_token.headers()})
        try:
            with urllib.request.urlopen(req, timeout=timeout or self.timeout) as r:
                raw = r.read()
        except urllib.error.HTTPError as e:  # ComfyUI explains validation errors in the body
            raw = e.read()
            try:
                detail = json.loads(raw)
            except ValueError:
                detail = raw.decode(errors="replace")[:500]
            raise ComfyError(f"ComfyUI answered {e.code}: {describe_error(detail)}") from None
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as e:
            raise _unreachable(self.url, e) from None
        return json.loads(raw) if raw else None

    def get_raw(self, path: str, timeout: float | None = None) -> tuple[int, bytes, dict]:
        """(status, body, headers) without raising on HTTP errors; raises ComfyError when unreachable."""
        try:
            with urllib.request.urlopen(urllib.request.Request(self.url + path, headers=shelf_token.headers()), timeout=timeout or self.timeout) as r:
                return r.status, r.read(), dict(r.headers)
        except urllib.error.HTTPError as e:
            return e.code, e.read(), dict(e.headers)
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as e:
            raise _unreachable(self.url, e) from None

    def known(self, needed: tuple[str, ...] = ()) -> "Client":
        """The engine as a request that must not wait on it asks it (New task's check and queueing): what it said
        before, at any age, each answer read once for the request. An old answer is asked for again behind the
        scenes. What it never said is asked for behind the scenes, and is listed in missed: the request goes on
        without it. needed: nodes whose definitions nothing can be worked out without (the model lists), asked for
        now when never said (only after the engine started). A view lives for one request."""
        view = copy.copy(self)  # the same kept answers, filled by the same refreshes
        view._seen, view.missed, view._needed = {}, set(), {f"/object_info/{n}" for n in needed}
        return view

    def get(self, path: str, cache_s: float = 0):
        """cache_s: an answer this recent is good as it is; 0: asked now (what was just installed).

        What ComfyUI offers (its nodes and their lists: /object_info) is never waited for once it was said: a kept
        answer of any age, or one said before ComfyShelf or the engine restarted, is given at once and asked for
        again behind the scenes. An engine at work on a long job can take longer to answer than a request may wait,
        for as long as the job lasts, and what it offers has not changed meanwhile. Asked now (0), it is waited for
        once: while the engine was just found silent, the kept answer is given in its place.

        Anything else (its queue, a job's history) is the engine's state now: an older answer is given only up to
        STALE_S, and never in place of one asked now."""
        if self._seen is not None:
            return self._kept(path, cache_s)
        offered = path.startswith("/object_info")
        hit = self._cache.get(path)
        if hit is None and path.startswith(NODE) and path not in self._before:
            # a node never asked for by itself: as every node's definition has it, when that was said
            every = self._cache.get(EVERY_NODE, (0.0, self._before.get(EVERY_NODE)))
            name = path[len(NODE):]
            if isinstance(every[1], dict) and name in every[1]:  # (one not among them may be new: asked for)
                hit = (every[0], {name: every[1][name]})
        if cache_s:
            age = time.time() - hit[0] if hit else None
            if hit and age < cache_s:
                return hit[1]
            if hit and (offered or age < STALE_S):
                self._refresh(path)
                return hit[1]
            if not hit and path in self._before:  # said before a restart: given at once, and asked for again
                self._refresh(path)
                return self._before[path]
        kept = offered and (hit is not None or path in self._before)
        if kept and time.time() - self._silent_at < SILENT_S:  # just found silent: not waited for again by every request
            self._refresh(path, tell=not cache_s)
            return hit[1] if hit else self._before[path]
        try:
            v = self._ask(path)
        except ComfyError as e:
            if offered and not kept and not str(e).startswith("ComfyUI answered"):
                self._refresh(path)  # never said, and not in the time a request may wait: asked for with patience, for the next one
            if not kept or str(e).startswith("ComfyUI answered"):
                raise
            self._silent_at = time.time()
            self._refresh(path, tell=True)
            return hit[1] if hit else self._before[path]
        if cache_s or offered:
            self._store(path, v)
        return v

    def _kept(self, path: str, cache_s: float):
        """A view's answer (known()): the kept one whatever its age, None when there is none. Never waits."""
        if path not in self._seen:
            hit = self._cache.get(path)
            if not hit and path in self._before:  # said before a restart: given while the engine says it again
                hit = (0.0, self._before[path])
            if not hit and path in self._needed:
                self._store(path, self._ask(path))
                hit = self._cache[path]
            if not hit or time.time() - hit[0] >= cache_s:
                self._refresh(path)
            if not hit:
                self.missed.add(path)
            self._seen[path] = hit[1] if hit else None
        return self._seen[path]

    def _refresh(self, path: str, tell: bool = False) -> None:
        """A cached answer asked for again, on a thread of its own (one at a time for a path). tell: someone asked for
        it as it is now and was given the kept one, so the pages are told if every node's answer is another
        (engine.nodes): what was just installed would else stay missing where it was asked for."""
        if tell and path == EVERY_NODE:
            self._owed = True
        if path in self._refreshing:
            return
        self._refreshing.add(path)

        def run():
            try:
                # nobody waits for this one: an engine at work is given the time it takes to say all its nodes
                new = self._ask(path, timeout=PATIENT_S if path.startswith("/object_info") else None)
                old = self._cache.get(path, (0.0, self._before.get(path)))[1]
                self._store(path, new)
                if path == EVERY_NODE and self._owed:
                    self._owed = False
                    if new != old:
                        from . import events
                        events.emit("engine.nodes", None, engine=None)
            except ComfyError:
                pass  # not answering: what is kept stays, and the next call that must have it says so
            finally:
                self._refreshing.discard(path)
        threading.Thread(target=run, name="comfy-refresh", daemon=True).start()

    # ---- files in ComfyUI's user folder (user/default/...)
    def user_files(self, folder: str) -> list[str]:
        """File names in a folder of ComfyUI's user data (e.g. workflows/shelf); [] if there's none. Read from the
        folder itself where this process has it (as they are written there): never waiting for an engine at work."""
        own = self._own("user")
        if own:
            base = self._under(own / "default", folder)
            return sorted(f.relative_to(base).as_posix() for f in base.rglob("*") if f.is_file() and f.name.lower().endswith(".json")) if base.is_dir() else []
        code, body, _ = self.get_raw("/userdata?" + urllib.parse.urlencode({"dir": folder, "recurse": "true", "split": "false"}))
        if code != 200:
            return []
        try:
            names = json.loads(body)
        except ValueError:
            return []
        return sorted(n for n in names if isinstance(n, str) and n.lower().endswith(".json"))

    def user_file(self, path: str):
        """A JSON file from ComfyUI's user data, or None. Read from the folder itself where this process has it."""
        own = self._own("user")
        if own:
            try:
                return json.loads(self._under(own / "default", path).read_text(encoding="utf-8"))
            except (OSError, ValueError):
                return None
        code, body, _ = self.get_raw("/userdata/" + urllib.parse.quote(path, safe=""))
        if code != 200:
            return None
        try:
            return json.loads(body)
        except ValueError:
            return None

    # ---- the engine's folders. Where this process has them (Docker: ComfyUI's input and user folders are
    # ComfyShelf's too), files are written there directly: saving a workflow or giving a job its image is then a
    # file write, and never waits for an engine that is busy generating. Against a ComfyUI elsewhere, they are sent.
    def _own(self, folder: str) -> Path | None:
        """The engine's folder as this process has it, when it can write there; else None."""
        p = self.models_dir.parent / folder if self.models_dir else None
        return p if p is not None and p.is_dir() and os.access(p, os.W_OK) else None

    @staticmethod
    def _under(base: Path, path: str) -> Path:
        p = (base / path).resolve()
        if base.resolve() not in p.parents:
            raise ComfyError(f"{path} is not a file of that folder.")
        return p

    def put_user_file(self, path: str, data: dict) -> None:
        """Write a JSON file into ComfyUI's user data (replacing one of that name)."""
        own = self._own("user")
        if own:
            p = self._under(own / "default", path)
            p.parent.mkdir(parents=True, exist_ok=True)
            whole.write(p, json.dumps(data, indent=1))
            return
        req = urllib.request.Request(self.url + "/userdata/" + urllib.parse.quote(path, safe="") + "?overwrite=true&full_info=true",
                                     data=json.dumps(data, indent=1).encode(), method="POST", headers={"content-type": "application/json", **shelf_token.headers()})
        try:
            urllib.request.urlopen(req, timeout=self.timeout).read()
        except urllib.error.HTTPError:
            raise ComfyError(f"ComfyUI could not save {path}.") from None
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError):
            raise ComfyError(f"ComfyUI is not reachable at {self.url}.") from None

    def _user_call(self, method: str, path: str, what: str) -> None:
        req = urllib.request.Request(self.url + path, data=b"" if method == "POST" else None, method=method, headers=shelf_token.headers())
        try:
            urllib.request.urlopen(req, timeout=self.timeout).read()
        except urllib.error.HTTPError:
            raise ComfyError(f"ComfyUI could not {what}.") from None
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError):
            raise ComfyError(f"ComfyUI is not reachable at {self.url}.") from None

    def move_user_file(self, src: str, dest: str) -> None:
        """Rename a file in ComfyUI's user data (never over another)."""
        own = self._own("user")
        if own:
            a, b = self._under(own / "default", src), self._under(own / "default", dest)
            if not a.is_file() or b.exists():
                raise ComfyError(f"ComfyUI could not rename {src}.")
            b.parent.mkdir(parents=True, exist_ok=True)
            a.rename(b)
            return
        q = lambda x: urllib.parse.quote(x, safe="")  # noqa: E731
        self._user_call("POST", f"/userdata/{q(src)}/move/{q(dest)}?overwrite=false", f"rename {src}")

    def delete_user_file(self, path: str) -> None:
        """Delete a file from ComfyUI's user data."""
        own = self._own("user")
        if own:
            p = self._under(own / "default", path)
            if not p.is_file():
                raise ComfyError(f"ComfyUI could not delete {path}.")
            p.unlink()
            return
        self._user_call("DELETE", "/userdata/" + urllib.parse.quote(path, safe=""), f"delete {path}")

    def object_info(self, cache_s: float = 60) -> dict:
        """Every node's definition. A request's view (known()) that has none kept asks the engine now: nothing that
        reads a workflow can go on without them (every node would look not installed)."""
        got = self.get(EVERY_NODE, cache_s=cache_s)
        if not got and self._seen is not None:
            self._needed.add(EVERY_NODE)
            self._seen.pop(EVERY_NODE, None)
            got = self.get(EVERY_NODE, cache_s=cache_s)
        return got or {}

    # ---- what ComfyUI offers
    def node(self, name: str, cache_s: float = 60) -> dict | None:
        """A node's definition (inputs, outputs), or None when ComfyUI doesn't have it (custom node not installed)."""
        return (self.get(f"/object_info/{name}", cache_s=cache_s) or {}).get(name)

    def combo(self, node: str, field: str, cache_s: float = 60) -> list[str]:
        if self._seen is not None:  # a view: each list worked out once for the request (its files' sizes are read)
            key = ("combo", node, field)
            if key not in self._seen:
                self._seen[key] = self._combo(node, field, cache_s)
            return self._seen[key]
        return self._combo(node, field, cache_s)

    def fresh_combo(self, node: str, field: str) -> list[str]:
        """A node's list of files as the engine has it now (a file moved or downloaded a moment ago is in it)."""
        out = self._combo(node, field, 0)
        if self._seen is not None:
            self._seen[("combo", node, field)] = out
        return out

    def _combo(self, node: str, field: str, cache_s: float) -> list[str]:
        spec = ((self.node(node, cache_s) or {}).get("input", {}).get("required", {}) or {}).get(field)
        if not spec:
            return []
        first = spec[0]
        if isinstance(first, list):          # classic nodes: [[options...], {...}]
            return self._real(field, first)
        if first == "COMBO" and len(spec) > 1:  # newer schema: ["COMBO", {"options": [...]}]
            return self._real(field, list(spec[1].get("options", [])))
        return []

    def _real(self, field: str, files: list[str]) -> list[str]:
        """Model files without the empty ones (0 bytes): those are notes, not models. Looked for in every model folder,
        in the order the engine reads them (app/folders.py): the first that has the file says."""
        kinds = MODEL_FOLDERS.get(field)
        if not self.models_dir or not kinds:
            return files
        from . import folders
        bases = [self.models_dir, *(f.path for f in folders.every() if f.slot != 1 and f.reachable())]

        def empty(f: str) -> bool:
            for base in bases:
                for d in kinds:
                    try:
                        return (base / d / f).stat().st_size == 0
                    except OSError:
                        continue
            return False  # in no folder this process sees (an engine elsewhere): can't tell
        return [f for f in files if not empty(f)]

    def options(self) -> dict:
        """File lists A-Z ignoring case; samplers and schedulers in ComfyUI's own order (related ones together)."""
        files = lambda names: sorted(names, key=str.casefold)
        return {
            "checkpoints": files(self.combo("CheckpointLoaderSimple", "ckpt_name")),
            "samplers": self.combo("KSampler", "sampler_name"),
            "schedulers": self.combo("KSampler", "scheduler"),
            "loras": files(self.combo("LoraLoaderModelOnly", "lora_name")),
            "upscalers": files(self.combo("UpscaleModelLoader", "model_name")),
        }

    def upload_image(self, path: Path, name: str) -> str:
        """Put an image into ComfyUI's input folder (for a LoadImage node); returns its name there."""
        return self.upload(Path(path).read_bytes(), name)

    def upload(self, data: bytes, name: str, mime: str = "image/png", overwrite: bool = True) -> str:
        """A file into ComfyUI's input folder; returns its name there (renamed if one exists and not overwriting)."""
        own = self._own("input")
        if own:
            p, n = self._under(own, Path(name).name), 1
            while p.exists() and not overwrite:  # as ComfyUI names a second one: "name (1).png"
                p, n = own / f"{Path(name).stem} ({n}){Path(name).suffix}", n + 1
            whole.write(p, data)  # (two engines can be handed the same picture at the same moment)
            self._cache = {k: v for k, v in self._cache.items() if not k.startswith("/object_info")}  # as below
            return p.name
        boundary = uuid.uuid4().hex
        part = lambda field, value: f"--{boundary}\r\nContent-Disposition: form-data; name=\"{field}\"\r\n\r\n{value}\r\n".encode()
        body = (part("type", "input") + part("overwrite", "true" if overwrite else "false")
                + f"--{boundary}\r\nContent-Disposition: form-data; name=\"image\"; filename=\"{name}\"\r\n"
                  f"Content-Type: {mime}\r\n\r\n".encode() + data + f"\r\n--{boundary}--\r\n".encode())
        req = urllib.request.Request(self.url + "/upload/image", data=body, method="POST",
                                     headers={"content-type": f"multipart/form-data; boundary={boundary}", **shelf_token.headers()})
        try:
            with urllib.request.urlopen(req, timeout=max(self.timeout, 60)) as r:
                out = json.loads(r.read())
        except urllib.error.HTTPError:
            raise ComfyError("ComfyUI refused the image upload.") from None
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError):
            raise ComfyError(f"ComfyUI is not reachable at {self.url}.") from None
        # the input folder changed: definitions that list its files (LoadImage) are read again
        self._cache = {k: v for k, v in self._cache.items() if not k.startswith("/object_info")}
        return out["name"]

    # ---- jobs
    def queue_prompt(self, graph: dict, prompt_id: str | None = None, extra: dict | None = None, workflow: dict | None = None) -> str:
        """Hand the engine a job (ComfyShelf's queue does, one at a time: jobqueue.tick). prompt_id: ours, so the
        engine runs it under the id everything else knows. workflow: the canvas it came from, saved in the images
        it makes (as ComfyUI's page does)."""
        # previews for the live preview, whatever ComfyUI's default (older versions ignore this)
        body = {"prompt": graph, "client_id": self.client_id, "extra_data": {"preview_method": "auto", **(extra or {})}}
        if workflow is not None:
            body["extra_data"]["extra_pnginfo"] = {"workflow": workflow}
        if prompt_id:
            body["prompt_id"] = prompt_id
        r = self._req("POST", "/prompt", body)
        if r.get("node_errors"):
            raise ComfyError("ComfyUI rejected the workflow: " + describe_error(r))
        return r["prompt_id"]

    def queue(self) -> tuple[set[str], set[str]]:
        running, pending = self.queue_items()
        ids = lambda items: {it[1] for it in items if isinstance(it, (list, tuple)) and len(it) > 1}
        return ids(running), ids(pending)

    def queue_items(self) -> tuple[list, list]:
        """(running, pending): the engine's [number, id, workflow, extra data, outputs] items."""
        q = self.get("/queue") or {}
        return q.get("queue_running", []), q.get("queue_pending", [])

    def state(self, fresh: bool = False) -> dict | None:
        """What the engine holds (engine/comfyshelf_live/state.py): the models loaded, the card's memory, the last
        job's peak. Asked at most once a second, unless fresh (a job just ended: its peak is read now).
        None: an engine without ComfyShelf's part, or one not answering."""
        hit = getattr(self, "_state", None)
        if hit and not fresh and time.time() - hit[0] < 1:
            return hit[1]
        try:
            v = self._req("GET", "/comfyshelf/state")
        except ComfyError:
            v = None
        self._state = (time.time(), v if isinstance(v, dict) and isinstance(v.get("card"), dict) else None)
        return self._state[1]

    def forget(self) -> None:
        """After changing the queue: read it again."""
        for k in [k for k in self._cache if k != "qm" and not k.startswith("/object_info")]:
            self._cache.pop(k, None)

    def running(self) -> tuple[str, dict] | None:
        """(prompt_id, graph) of the task being executed now (ComfyUI lists it, Queue Manager or not)."""
        for it in (self.get("/queue") or {}).get("queue_running", []):
            if isinstance(it, list) and len(it) > 2 and isinstance(it[2], dict):
                return it[1], it[2]
        return None

    def _item(self, prompt_id: str) -> list | None:
        """A task's queue item [number, id, graph, extra_data, ...], while queued or running, or from the history."""
        running, pending = self.queue_items()
        for it in list(running) + list(pending):
            if isinstance(it, (list, tuple)) and len(it) > 2 and it[1] == prompt_id:
                return list(it)
        p = (self.history(prompt_id) or {}).get("prompt")
        return p if isinstance(p, list) and len(p) > 2 else None

    def graph_of(self, prompt_id: str) -> dict | None:
        """A task's workflow (API format), while queued or running, or from the history once done."""
        it = self._item(prompt_id)
        return it[2] if it else None

    def workflow_of(self, prompt_id: str) -> dict | None:
        """For ComfyUI's editor: the workflow with its layout when the task was queued from there, else the graph."""
        it = self._item(prompt_id)
        if not it:
            return None
        extra = it[3] if len(it) > 3 and isinstance(it[3], dict) else {}
        return (extra.get("extra_pnginfo") or {}).get("workflow") or it[2]

    def interrupt(self, prompt_id: str) -> None:
        """Stop this task if it is the one running (ComfyUI ignores the call otherwise)."""
        if not prompt_id:  # without an id ComfyUI stops whatever is running
            raise ValueError("no task id")
        self._req("POST", "/interrupt", {"prompt_id": prompt_id})

    def forget_run(self, prompt_id: str) -> None:
        """The engine's record of a job that ended, gone: queued again under its id, that record would read as its end."""
        self._req("POST", "/history", {"delete": [prompt_id]})

    def history(self, prompt_id: str) -> dict | None:
        return (self.get(f"/history/{prompt_id}") or {}).get(prompt_id)


def describe_error(d) -> str:
    """Turn ComfyUI's error JSON into one readable line."""
    if not isinstance(d, dict):
        return str(d)
    parts = []
    err = d.get("error")
    if isinstance(err, dict):
        parts.append(err.get("message") or err.get("type") or "")
        if err.get("details"):
            parts.append(str(err["details"]))
    for nid, ne in (d.get("node_errors") or {}).items():
        for e in ne.get("errors", [])[:3]:
            parts.append(f"node {nid} ({ne.get('class_type')}): {e.get('message')} {e.get('details', '')}".strip())
    return "; ".join(p for p in parts if p) or json.dumps(d)[:300]


def on_nvidia(client: Client) -> bool:
    """Whether the engine computes on an NVIDIA card. Taken as so while it cannot be told."""
    try:
        devices = (client.get("/system_stats", cache_s=3600) or {}).get("devices") or []
    except ComfyError:
        return True
    return not devices or any("nvidia" in str(d.get("name", "")).lower() for d in devices)
