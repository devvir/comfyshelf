"""A language model server on this machine or network, as another way to write (prompting.writers): Ollama, or anything
that answers as OpenAI's API does (llama.cpp, LM Studio, vLLM). Its address is a setting; Ollama's own is tried until one
is given. Its models are listed as it says them, and one is used only when it is chosen.

And a service on the internet that answers as OpenAI's API does (CLOUD), when root offers one: its own address and key.
A model of it is named apart ("cloud:..."), and says in its label that the text leaves ComfyShelf. What is sent is the
instructions and the text to write from: no name of a user, no file, no address of this machine's.

An answer is asked for beside the request, in a thread of its own, and read as it is written: the pages hear how far it
is (prompt.progress), and stopping it closes the connection, which stops the server too. It is no job: the queue and the
engines have no part in it."""
from __future__ import annotations

import http.client
import json
import logging
import os
import re
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from . import peek

log = logging.getLogger("comfyshelf.writing")
TYPE = "server"           # what a writer of these is, as prompting.writers says it
SILENT_S = 600            # with nothing said for this long (a large model being loaded, a long story read), it is given up
_running: dict[int, threading.Event] = {}  # the rewrites being written now, and what stops each
_pool = ThreadPoolExecutor(4, "writing")
_listed: dict[str, tuple[float, list[dict]]] = {}
LOST = "ComfyShelf restarted before the language model had finished. Ask again."


class ServerError(RuntimeError):
    """The server did not write, with a sentence that says why."""


CLOUD = "cloud"            # how a model of the service on the internet is named: "cloud:<its name there>"
CLOUD_SAYS = "cloud: your text leaves ComfyShelf"  # in the label of each of them, wherever a model is chosen
CLOUD_WAIT = 10.0          # seconds its list of models may take (a service on the internet, not a machine beside this one)


def _where(cloud: bool = False) -> tuple[str, str]:
    from .. import prefs
    p = prefs.now().comfy.writing
    if cloud:
        return (p.cloud_server.rstrip("/").removesuffix("/v1"), p.cloud_key) if p.cloud else ("", "")
    base = p.server.rstrip("/").removesuffix("/v1")
    if os.environ.get("SHELF_DESKTOP") == "1":  # Docker Desktop: this machine is the containers' own there, the computer has a name
        base = re.sub(r"^(https?://)(127\.0\.0\.1|localhost)(?=[:/]|$)", r"\1host.docker.internal", base)
    return base, p.key


def _open(path: str, body: dict | None = None, timeout: float = 2.0, cloud: bool = False):
    base, key = _where(cloud)
    if not base:
        raise ServerError("No cloud language model service is set." if cloud else "No language model server is set.")
    req = urllib.request.Request(base + path, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Content-Type": "application/json", "User-Agent": "ComfyShelf", **({"Authorization": f"Bearer {key}"} if key else {})})
    return urllib.request.urlopen(req, timeout=timeout)


def _get(path: str, cloud: bool = False) -> dict:
    with _open(path, timeout=CLOUD_WAIT if cloud else 2.0, cloud=cloud) as r:
        got = json.loads(r.read(4 << 20))
    return got if isinstance(got, dict) else {}


def models() -> list[dict]:
    """The models the server has that write: {file, type, label}. None when there is no server. Asked for once, then
    given as last read while they are read again beside: a server that is away keeps nobody waiting."""
    return [*_local(), *cloud_models()]


def _local() -> list[dict]:
    base, _ = _where()
    if not base:
        return []
    if base not in _listed:
        return _read(base)
    at, got = _listed[base]
    if time.monotonic() - at > 20:
        _listed[base] = (time.monotonic(), got)
        _pool.submit(_read, base)
    return got


_cloud: dict[str, tuple[float, list[str]]] = {}  # what the service lists, by its address: asked for beside, never waited for


def _cloud_read(base: str) -> None:
    try:
        names = [m["id"] for m in _get("/v1/models", cloud=True).get("data") or [] if "embed" not in m["id"]]
    except (OSError, ValueError, KeyError, TypeError, http.client.HTTPException, ServerError):
        names = []
    _cloud[base] = (time.monotonic(), names)


def cloud_models() -> list[dict]:
    """The models of the service on the internet, when root offers one: those root named, else those it lists (read
    beside: nobody waits for the internet to see the models of this machine)."""
    from .. import limits, prefs
    base, _ = _where(cloud=True)
    if not base or not limits.allows("cloud"):  # (root's word for this user: a user it was not given to never sees one)
        return []
    names = [n.strip() for n in prefs.now().comfy.writing.cloud_models.split(",") if n.strip()]
    if not names:
        at, names = _cloud.get(base, (None, []))
        if at is None or time.monotonic() - at > 300:  # (None: never asked. The clock counts from the machine's start, so no number means that)
            _cloud[base] = (time.monotonic(), names)
            _pool.submit(_cloud_read, base)
    return [{"file": f"{CLOUD}:{n}", "type": TYPE, "label": f"{n}, {CLOUD_SAYS}", "size": _billions(n), "cloud": True} for n in names]


def _billions(said) -> float | None:
    """How many billions of parameters: "8.0B", or in a name ("qwen3-30b")."""
    m = re.search(r"(?<![\w.])(\d+(?:\.\d+)?)\s*b\b", str(said or ""), re.I)
    return float(m[1]) if m else None


def _read(base: str) -> list[dict]:
    try:
        try:
            names = [(m["name"], "ollama", _billions((m.get("details") or {}).get("parameter_size"))) for m in _get("/api/tags").get("models") or [] if "embed" not in m["name"] and "bert" not in json.dumps(m.get("details") or {})]
        except (urllib.error.HTTPError, ValueError, KeyError):  # another server: as OpenAI's API lists them
            names = [(m["id"], "openai", _billions(m["id"])) for m in _get("/v1/models").get("data") or [] if "embed" not in m["id"]]
    except (OSError, ValueError, KeyError, http.client.HTTPException):
        names = []
    got = [{"file": f"{how}:{name}", "type": TYPE, "label": name.removesuffix(":latest"), "size": size} for name, how, size in names]
    _listed.clear()
    _listed[base] = (time.monotonic(), got)
    return got


def _ask(how: str, model: str, system: str, text: str, length: int):
    """The request for an answer, streamed: the open answer."""
    from .. import prefs
    from . import room as roomy
    p, length = prefs.now().comfy.writing, roomy(length)
    told = [{"role": "system", "content": system}, {"role": "user", "content": text}]
    if how == "ollama":
        # its context is 4,096 tokens unless said: a longer story would lose its beginning without a word
        room = p.context or min(65536, (len(system) + len(text)) // 3 + length + 512)
        return _open("/api/chat", {"model": model, "messages": told, "stream": True, "think": p.think, "options": {"num_ctx": room, "num_predict": length, "temperature": p.temperature, "top_p": p.top_p, "top_k": p.top_k, "repeat_penalty": p.repeat}}, SILENT_S)
    asked = {"model": model, "messages": told, "stream": True, "max_tokens": length, "temperature": p.temperature, "top_p": p.top_p}
    try:
        return _open("/v1/chat/completions", asked, SILENT_S, cloud=how == CLOUD)
    except urllib.error.HTTPError as e:
        if how != CLOUD or e.code != 400:
            raise
        # some services name the length otherwise, and take no settings for how words are chosen: asked once more their way
        asked = {"model": model, "messages": told, "stream": True, "max_completion_tokens": length}
        return _open("/v1/chat/completions", asked, SILENT_S, cloud=True)


def _pieces(how: str, answer):
    """What the model says, as it says it."""
    for raw in answer:
        line = raw.decode("utf-8", "replace").strip().removeprefix("data:").strip()
        if not line or line == "[DONE]" or line[0] != "{":
            continue
        got = json.loads(line)
        if got.get("error"):
            raise ServerError(str(got["error"].get("message") if isinstance(got["error"], dict) else got["error"]))
        yield (got.get("message") or {}).get("content") or "" if how == "ollama" else ((got.get("choices") or [{}])[0].get("delta") or {}).get("content") or ""


def _why(e: Exception, cloud: bool = False) -> str:
    who = "The cloud language model service" if cloud else "The language model server"
    if isinstance(e, ServerError):
        return str(e) if str(e) == peek.REPEATS or str(e).startswith("No ") else f"{who} answered: {e}"
    if isinstance(e, urllib.error.HTTPError):
        try:
            said = json.loads(e.read(4096)).get("error")
            said = said.get("message") if isinstance(said, dict) else said
        except (ValueError, AttributeError, OSError):
            said = None
        return f"{who} answered: {said or f'error {e.code}'}"
    return f"{who} is not answering. Check its address in Settings, ComfyUI."


def write(rid: int, profile: int, file: str, system: str, text: str, length: int) -> None:
    """A rewrite (its row's id) asked of the server. Its answer is kept when it is there (prompting.written)."""
    stop = _running[rid] = threading.Event()
    how, _, model = file.partition(":")

    def go() -> None:
        from .. import db, events, prompting
        said, n, error = [], 0, None
        try:
            with _ask(how, model, system, text, length) as answer:
                for piece in _pieces(how, answer):
                    if stop.is_set():
                        break
                    if piece:
                        said.append(piece)
                        n += 1
                        peek.tell(rid, profile, whole := "".join(said), n)
                        if peek.repeats(whole):  # (leaving closes the connection, which stops it)
                            raise ServerError(peek.REPEATS)
        except (OSError, ValueError, http.client.HTTPException, ServerError) as e:
            log.warning("the language model server: %s", type(e).__name__)  # (not what it said: an answer can repeat the text it was sent)
            error = _why(e, how == CLOUD)
        whole = prompting.tidy("".join(said))
        try:
            prompting.written(db.connect(), rid, None if stop.is_set() or error else whole or None,
                              "The rewrite was cancelled." if stop.is_set() else error or "The language model gave no answer.")
        finally:
            _running.pop(rid, None)
        events.emit("prompt.rewritten", profile, id=rid)
    _pool.submit(go)


def writing(rid: int) -> bool:
    return rid in _running


def stop(rid: int) -> bool:
    """One being written, stopped. Whether it was."""
    s = _running.get(rid)
    if s:
        s.set()
    return s is not None
