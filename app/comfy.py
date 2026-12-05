"""Minimal ComfyUI HTTP client (standard library only).

Endpoints used: GET /object_info/<Node>, POST /prompt, GET /queue, GET /history/<prompt_id>, POST /upload/image.
"""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

class ComfyError(Exception):
    """starting: the engine's machine answers but nothing listens yet (connection refused): ComfyUI is starting up,
    not down. The page shows a wait instead of an error."""

    def __init__(self, msg: str, starting: bool = False):
        super().__init__(msg)
        self.starting = starting


def _unreachable(url: str, e: Exception) -> "ComfyError":
    reason = getattr(e, "reason", e)
    return ComfyError(f"ComfyUI not reachable at {url} ({reason})", starting=isinstance(reason, ConnectionRefusedError))


# model file inputs -> ComfyUI's models folders (the newer name and the old one)
MODEL_FOLDERS = {"ckpt_name": ("checkpoints",), "unet_name": ("diffusion_models", "unet"), "lora_name": ("loras",),
                 "vae_name": ("vae",), **{k: ("text_encoders", "clip") for k in ("clip_name", "clip_name1", "clip_name2", "clip_name3", "clip_name4")}}


QM = "/queue_manager"


class Client:
    def __init__(self, url: str, timeout: float = 8.0, client_id: str | None = None, models_dir: Path | None = None):
        self.url = url.rstrip("/")
        self.models_dir = models_dir  # to leave out empty placeholder files (a note that a model was tried and deleted)
        # tasks queued with this id send their progress and previews to the websocket with the same id
        self.client_id = client_id or "comfyshelf-" + uuid.uuid4().hex[:8]
        self.timeout = timeout
        self._cache: dict[str, tuple[float, object]] = {}

    def set_url(self, url: str) -> None:
        """Another ComfyUI (the setting changed): nothing cached from the old one."""
        self.url = url.rstrip("/")
        self._cache.clear()

    def _req(self, method: str, path: str, body: dict | None = None):
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(self.url + path, data=data, method=method, headers={"content-type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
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

    def get_raw(self, path: str) -> tuple[int, bytes, dict]:
        """(status, body, headers) without raising on HTTP errors; raises ComfyError when unreachable."""
        try:
            with urllib.request.urlopen(self.url + path, timeout=self.timeout) as r:
                return r.status, r.read(), dict(r.headers)
        except urllib.error.HTTPError as e:
            return e.code, e.read(), dict(e.headers)
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as e:
            raise _unreachable(self.url, e) from None

    def get(self, path: str, cache_s: float = 0):
        if cache_s:
            hit = self._cache.get(path)
            if hit and time.time() - hit[0] < cache_s:
                return hit[1]
        v = self._req("GET", path)
        if cache_s:
            self._cache[path] = (time.time(), v)
        return v

    # ---- files in ComfyUI's user folder (user/default/...)
    def user_files(self, folder: str) -> list[str]:
        """File names in a folder of ComfyUI's user data (e.g. workflows/shelf); [] if there's none."""
        code, body, _ = self.get_raw("/userdata?" + urllib.parse.urlencode({"dir": folder, "recurse": "true", "split": "false"}))
        if code != 200:
            return []
        try:
            names = json.loads(body)
        except ValueError:
            return []
        return sorted(n for n in names if isinstance(n, str) and n.lower().endswith(".json"))

    def user_file(self, path: str):
        """A JSON file from ComfyUI's user data, or None."""
        code, body, _ = self.get_raw("/userdata/" + urllib.parse.quote(path, safe=""))
        if code != 200:
            return None
        try:
            return json.loads(body)
        except ValueError:
            return None

    def put_user_file(self, path: str, data: dict) -> None:
        """Write a JSON file into ComfyUI's user data (replacing one of that name)."""
        req = urllib.request.Request(self.url + "/userdata/" + urllib.parse.quote(path, safe="") + "?overwrite=true&full_info=true",
                                     data=json.dumps(data, indent=1).encode(), method="POST", headers={"content-type": "application/json"})
        try:
            urllib.request.urlopen(req, timeout=self.timeout).read()
        except urllib.error.HTTPError as e:
            raise ComfyError(f"ComfyUI didn't save {path} ({e.code})") from None
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as e:
            raise ComfyError(f"ComfyUI not reachable at {self.url} ({getattr(e, 'reason', e)})") from None

    def object_info(self, cache_s: float = 60) -> dict:
        """Every node's definition."""
        return self.get("/object_info", cache_s=cache_s) or {}

    # ---- what ComfyUI offers
    def node(self, name: str, cache_s: float = 60) -> dict | None:
        """A node's definition (inputs, outputs), or None when ComfyUI doesn't have it (custom node not installed)."""
        return (self.get(f"/object_info/{name}", cache_s=cache_s) or {}).get(name)

    def combo(self, node: str, field: str, cache_s: float = 60) -> list[str]:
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
        """Model files without the empty ones (0 bytes): those are notes, not models."""
        folders = MODEL_FOLDERS.get(field)
        if not self.models_dir or not folders:
            return files

        def empty(f: str) -> bool:
            for d in folders:
                try:
                    return (self.models_dir / d / f).stat().st_size == 0
                except OSError:
                    continue
            return False  # not under this models folder (extra_model_paths): can't tell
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
        boundary = uuid.uuid4().hex
        part = lambda field, value: f"--{boundary}\r\nContent-Disposition: form-data; name=\"{field}\"\r\n\r\n{value}\r\n".encode()
        body = (part("type", "input") + part("overwrite", "true" if overwrite else "false")
                + f"--{boundary}\r\nContent-Disposition: form-data; name=\"image\"; filename=\"{name}\"\r\n"
                  f"Content-Type: {mime}\r\n\r\n".encode() + data + f"\r\n--{boundary}--\r\n".encode())
        req = urllib.request.Request(self.url + "/upload/image", data=body, method="POST",
                                     headers={"content-type": f"multipart/form-data; boundary={boundary}"})
        try:
            with urllib.request.urlopen(req, timeout=max(self.timeout, 60)) as r:
                out = json.loads(r.read())
        except urllib.error.HTTPError as e:
            raise ComfyError(f"ComfyUI refused the image upload ({e.code})") from None
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as e:
            raise ComfyError(f"ComfyUI not reachable at {self.url} ({getattr(e, 'reason', e)})") from None
        # the input folder changed: definitions that list its files (LoadImage) are read again
        self._cache = {k: v for k, v in self._cache.items() if not k.startswith("/object_info")}
        return out["name"]

    # ---- jobs
    def queue_prompt(self, graph: dict, front: bool = False, workflow: dict | None = None) -> str:
        """front: ahead of everything waiting (not the job already running). workflow: the canvas it came from,
        saved in the images it makes (as ComfyUI's page does)."""
        # previews for the live preview, whatever ComfyUI's default (older versions ignore this)
        body = {"prompt": graph, "client_id": self.client_id, "extra_data": {"preview_method": "auto"}}
        if workflow is not None:
            body["extra_data"]["extra_pnginfo"] = {"workflow": workflow}
        if front:
            body["front"] = True
        r = self._req("POST", "/prompt", body)
        if r.get("node_errors"):
            raise ComfyError("ComfyUI rejected the workflow: " + describe_error(r))
        return r["prompt_id"]

    def queue(self) -> tuple[set[str], set[str]]:
        running, pending = self.queue_items()
        ids = lambda items: {it[1] for it in items if isinstance(it, (list, tuple)) and len(it) > 1}
        return ids(running), ids(pending)

    # ---- the queue, whoever holds it: ComfyUI, or the Queue Manager extension
    # (github.com/QuietNoise/comfyui_queue_manager), which keeps pending jobs in its own database
    # and hands ComfyUI one at a time: ComfyUI's /queue then lists none of them.
    def manager(self) -> bool:
        hit = self._cache.get("qm")
        if hit and time.time() - hit[0] < 120:
            return hit[1]
        v = self.get_raw(QM + "/version")[0] == 200
        self._cache["qm"] = (time.time(), v)
        return v

    def queue_items(self) -> tuple[list, list]:
        """(running, pending): ComfyUI's [number, id, workflow, extra data, outputs] items, pending in run order."""
        q = self.get("/queue") or {}
        running, pending = q.get("queue_running", []), q.get("queue_pending", [])
        if not self.manager():
            return running, pending
        return running, self._manager_pending(tuple(it[1] for it in running if isinstance(it, list) and len(it) > 1))

    def _manager_pending(self, running: tuple) -> list:
        """Every pending job of the Queue Manager, page by page; read again when its count, first job or
        the running one change, or after a while (or after a move: forget())."""
        def page(n: int, size: int) -> dict:
            return self._req("GET", f"{QM}/queue?route=queue&page={n}&page_size={size}") or {}
        head = page(0, 1)
        info, first = head.get("info") or {}, (head.get("pending") or [[None, None]])[0][1]
        key = (info.get("total"), first, running)
        hit = self._cache.get("qm_pending")
        if hit and hit[1] == key and time.time() - hit[0] < 20:
            return hit[2]
        out, n = [], 0
        while True:
            r = page(n, 200)
            out += r.get("pending") or []
            last = (r.get("info") or {}).get("last_page", 0)
            if n >= last or not r.get("pending"):
                break
            n += 1
        self._cache["qm_pending"] = (time.time(), key, out)
        return out

    def manager_paused(self) -> bool | None:
        if not self.manager():
            return None
        return bool((self.get(QM + "/playback", cache_s=15) or {}).get("paused"))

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
