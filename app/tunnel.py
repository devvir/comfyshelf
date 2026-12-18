"""A tunnel to the page, when one is running on this machine: ngrok.

ngrok gives a machine a public address without touching the router (`ngrok http 8865`). While it runs, its agent
answers on this machine (127.0.0.1:4040) with the tunnels it holds; the one pointing at the page's port is the
page's address from outside. Nothing outside this machine is asked. ComfyShelf does not start or stop ngrok."""
from __future__ import annotations

import json
import os
import re
import urllib.request

AGENTS = ("http://127.0.0.1:4040", "http://127.0.0.1:4041")  # a second agent takes the next port


def agents() -> tuple[str, ...]:
    """Where ngrok's agent answers: this machine; on Docker Desktop (SHELF_DESKTOP), the computer, which this
    container reaches by that name (its 127.0.0.1 is the containers' own network)."""
    if os.environ.get("SHELF_DESKTOP") == "1":
        return tuple(a.replace("127.0.0.1", "host.docker.internal") for a in AGENTS)
    return AGENTS


def web_port() -> str:
    return os.environ.get("WEB_PORT", "8865")


def public_url() -> str | None:
    """The address ngrok gives the page, if it is running a tunnel to the page's port (https first)."""
    found = []
    for agent in agents():
        try:
            with urllib.request.urlopen(f"{agent}/api/tunnels", timeout=0.4) as r:  # noqa: S310 - this machine
                tunnels = json.load(r).get("tunnels") or []
        except (OSError, ValueError):
            continue
        for t in tunnels:
            addr = str((t.get("config") or {}).get("addr") or "")
            m = re.search(r":(\d+)/?$", addr) or re.fullmatch(r"(\d+)", addr)
            if m and m.group(1) == web_port() and str(t.get("public_url") or "").startswith("http"):
                found.append(t["public_url"])
    return next((u for u in found if u.startswith("https")), found[0] if found else None)
