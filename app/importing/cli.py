"""./shelf import ADDRESS: the import of another ComfyShelf from the terminal (notes/design/import.md, section 7). It asks
this install's own page to do it, as Library > Import does, signed in as root (whoever runs it here runs ComfyShelf).
The questions are asked here, each with its suggested answer as the default; without a terminal, those answers are
taken."""
from __future__ import annotations

import getpass
import json
import sys
import time
import urllib.error
import urllib.request

from .. import db, users

KINDS = {"images": "Images and videos", "details": "Their details", "inspections": "Inspect results and scores",
         "users": "Users and their spaces", "models": "Models", "workflows": "Workflows and templates", "uploads": "Uploads",
         "packs": "Node packs", "times": "Generation times", "queue": "Queued jobs", "trash": "Images and videos in the trash"}
ANSWERS = {"same": "the same people", "different": "different people", "ours": "keep this install's", "theirs": "take theirs",
           "both": "keep both", "skip": "skip theirs"}
RUNNING = ("checking", "fetching", "applying")


class Here:
    """This install's page, as root."""

    def __init__(self, port: int):
        c = db.connect()
        root = users.root(c)
        from .. import access
        self.base, self.cookie = f"http://127.0.0.1:{port}", f"{access.COOKIE}={users.session(root, users.own_profile(c, root))}"

    def call(self, method: str, path: str, body: dict | None = None):
        req = urllib.request.Request(self.base + path, method=method, data=json.dumps(body).encode() if body is not None else None,
                                     headers={"Cookie": self.cookie, "Content-Type": "application/json", "Accept": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            try:
                said = json.load(e).get("detail")
            except ValueError:
                said = None
            raise SystemExit(said or f"ComfyShelf answered with an error ({e.code}).") from None
        except OSError:
            raise SystemExit("ComfyShelf is not answering here. Run ./shelf to start it, then run ./shelf import again.") from None

    def wait(self, stage: str, show=lambda s: None) -> dict:
        while True:
            s = self.call("GET", "/api/import")
            if s["stage"] != stage:
                return s
            show(s)
            time.sleep(1)


def _size(n: int | None) -> str:
    n = n or 0
    return f"{n / 1e9:.1f} GB" if n >= 1e9 else f"{round(n / 1e6)} MB" if n >= 1e6 else f"{max(1, round(n / 1e3))} KB"


def brings(kind: str, k: dict) -> str:
    if not k["n"]:
        return "none"
    if kind == "users":
        return f"{k['n']}, {k.get('new') or 0} new"
    if k.get("fetch") is None:
        return str(k["n"])
    return f"{k['n']}, {k['fetch']} to fetch ({_size(k.get('bytes'))})" if k["fetch"] else f"{k['n']}, all here"


def question(q: dict) -> str:
    items, n = q.get("items") or [], len(q.get("items") or []) or q.get("n") or 0
    listed = ", ".join(items[:5]) + (f" and {len(items) - 5} more" if len(items) > 5 else "")
    return {"users": f"Users on both installs: {listed}. Are they the same people?",
            "details": f"{n} files or prompts have a different value on each install. Which value is kept?",
            "attributes": f"Attributes defined differently on each install: {listed}. Which definition is kept?",
            "packs": f"Node packs at another version there: {listed}. Which version is kept?",
            }.get(q["id"], f"{q['id'].capitalize()} with the same name here and another content there: {listed}. Keep both, or skip theirs?")


def kinds_of(text: str | None) -> list[str]:
    if not text:
        return []
    out = [k.strip() for k in text.split(",") if k.strip()]
    if bad := [k for k in out if k not in KINDS]:
        raise SystemExit(f"Unknown kinds: {', '.join(bad)}. The kinds are {', '.join(KINDS)}.")
    return out


def ask(prompt: str, default: str) -> str:
    if not sys.stdin.isatty():
        return default
    try:
        return input(prompt).strip() or default
    except EOFError:
        return default


def run(port: int, address: str, only: str | None, also: str | None) -> int:
    here = Here(port)
    now = here.call("GET", "/api/import")
    if now and now["stage"] in RUNNING:
        raise SystemExit("An import is running already. Its progress is in Library > Import.")
    password = getpass.getpass("Root's password on the other ComfyShelf (Enter if it has none): ") if sys.stdin.isatty() else sys.stdin.readline().rstrip("\n")
    print(f"Checking {address}...")
    here.call("POST", "/api/import/check", {"address": address, "password": password})
    s = here.wait("checking")
    if s["stage"] == "failed":
        raise SystemExit(s["error"])
    choices = dict(s["choices"])
    if only_kinds := kinds_of(only):
        choices = {k: k in only_kinds for k in choices}
    for k in kinds_of(also):
        choices[k] = True
    s = here.call("PUT", "/api/import/choices", {"choices": choices, "answers": {}})
    print()
    for k, v in s["kinds"].items():
        print(f"  [{'x' if s['choices'].get(k) else ' '}] {KINDS.get(k, k):<28} {brings(k, v)}")
    print()
    answers = {}
    for q in (q for q in s["questions"] if s["choices"].get(q["about"])):
        print(question(q))
        labels = " / ".join(f"{i}. {ANSWERS.get(a, a)}" for i, a in enumerate(q["answers"], 1))
        got = ask(f"  {labels} [1]: ", "1")
        pick = q["answers"][int(got) - 1] if got.isdigit() and 1 <= int(got) <= len(q["answers"]) else q["answer"]
        answers[q["id"]] = pick
    if answers:
        s = here.call("PUT", "/api/import/choices", {"choices": {}, "answers": answers})
    for r in s.get("room") or []:
        print(r)
    if s.get("room"):
        return 1
    if not any(s["choices"].values()):
        print("Nothing is ticked. Nothing was imported.")
        return 0
    if ask("Import? [Y/n] ", "y").lower() not in ("y", "yes"):
        here.call("DELETE", "/api/import")
        print("Nothing was imported.")
        return 0
    here.call("POST", "/api/import/start")

    def show(s):
        p = s.get("progress") or {}
        if s["stage"] == "fetching" and p:
            print(f"\r  Fetching: {p['done_files']} of {p['files']} files, {_size(p['done_bytes'])} of {_size(p['bytes'])}   ", end="", flush=True)
        elif s["stage"] == "applying":
            print(f"\r  Adding {KINDS.get(s.get('step') or '', s.get('step') or '').lower():<40}", end="", flush=True)

    s = here.wait("fetching", show)
    s = here.wait("applying", show) if s["stage"] == "applying" else s
    print()
    if s["stage"] != "done":
        raise SystemExit(s.get("error") or "The import stopped. Run ./shelf import again to go on: the files fetched so far are kept.")
    added = [f"{KINDS.get(k, k)}: {n}" for k, n in (s.get("applied") or {}).items() if n]
    print("Import finished. " + (", ".join(added) if added else "Everything was here already."))
    here.call("DELETE", "/api/import")
    return 0
