"""Minimal ComfyUI HTTP client (standard library only).

Endpoints used: GET /object_info/<Node>, POST /prompt, GET /queue, GET /history/<prompt_id>.
"""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid

class ComfyError(Exception):
    pass


class Client:
    def __init__(self, url: str, timeout: float = 8.0, client_id: str | None = None):
        self.url = url.rstrip("/")
        # tasks queued with this id send their progress and previews to the websocket with the same id
        self.client_id = client_id or "comfyshelf-" + uuid.uuid4().hex[:8]
        self.timeout = timeout
        self._cache: dict[str, tuple[float, object]] = {}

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
            raise ComfyError(f"ComfyUI not reachable at {self.url} ({getattr(e, 'reason', e)})") from None
        return json.loads(raw) if raw else None

    def get_raw(self, path: str) -> tuple[int, bytes, dict]:
        """(status, body, headers) without raising on HTTP errors; raises ComfyError when unreachable."""
        try:
            with urllib.request.urlopen(self.url + path, timeout=self.timeout) as r:
                return r.status, r.read(), dict(r.headers)
        except urllib.error.HTTPError as e:
            return e.code, e.read(), dict(e.headers)
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as e:
            raise ComfyError(f"ComfyUI not reachable at {self.url} ({getattr(e, 'reason', e)})") from None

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

    # ---- what ComfyUI offers
    def combo(self, node: str, field: str) -> list[str]:
        info = self.get(f"/object_info/{node}", cache_s=60) or {}
        spec = (info.get(node, {}).get("input", {}).get("required", {}) or {}).get(field)
        if not spec:
            return []
        first = spec[0]
        if isinstance(first, list):          # classic nodes: [[options...], {...}]
            return first
        if first == "COMBO" and len(spec) > 1:  # newer schema: ["COMBO", {"options": [...]}]
            return list(spec[1].get("options", []))
        return []

    def options(self) -> dict:
        """File lists A-Z ignoring case; samplers and schedulers in ComfyUI's own order (related ones together)."""
        files = lambda names: sorted(names, key=str.casefold)
        return {
            "checkpoints": files(self.combo("CheckpointLoaderSimple", "ckpt_name")),
            "samplers": self.combo("KSampler", "sampler_name"),
            "schedulers": self.combo("KSampler", "scheduler"),
            "loras": files(self.combo("LoraLoaderModelOnly", "lora_name")),
        }

    # ---- jobs
    def queue_prompt(self, graph: dict, front: bool = False) -> str:
        """front: ahead of everything waiting (not the job already running)."""
        # previews for the live preview, whatever ComfyUI's default (older versions ignore this)
        body = {"prompt": graph, "client_id": self.client_id, "extra_data": {"preview_method": "auto"}}
        if front:
            body["front"] = True
        r = self._req("POST", "/prompt", body)
        if r.get("node_errors"):
            raise ComfyError("ComfyUI rejected the workflow: " + describe_error(r))
        return r["prompt_id"]

    def queue(self) -> tuple[set[str], set[str]]:
        q = self.get("/queue") or {}
        ids = lambda items: {it[1] for it in items if isinstance(it, list) and len(it) > 1}
        return ids(q.get("queue_running", [])), ids(q.get("queue_pending", []))

    def running(self) -> tuple[str, dict] | None:
        """(prompt_id, graph) of the task being executed now."""
        for it in (self.get("/queue") or {}).get("queue_running", []):
            if isinstance(it, list) and len(it) > 2 and isinstance(it[2], dict):
                return it[1], it[2]
        return None

    def graph_of(self, prompt_id: str) -> dict | None:
        """A task's workflow, while queued or running, or from the history once done."""
        q = self.get("/queue") or {}
        for it in q.get("queue_running", []) + q.get("queue_pending", []):
            if isinstance(it, list) and len(it) > 2 and it[1] == prompt_id:
                return it[2]
        h = self.history(prompt_id)
        p = (h or {}).get("prompt")
        return p[2] if isinstance(p, list) and len(p) > 2 else None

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
