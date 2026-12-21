"""The other ComfyShelf, reached through its page address as root (its routes in routes/export.py). A request is
the page's own: signed in with root's password, its session kept for the fetch."""
from __future__ import annotations

import ipaddress
import json
import socket
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

TIMEOUT = 30
CONNECT = 5  # an address with nothing behind it is said in seconds, not after every request's whole timeout
CHUNK = 1 << 20


class Unreachable(Exception):
    """The other install did not answer, refused the password, or is too old: said in a sentence."""


LOCAL_NAMES = (".local", ".lan", ".home", ".internal", ".ts.net")  # this network's names, and Tailscale's (encrypted)
TAILSCALE = ipaddress.ip_network("100.64.0.0/10")


def _local_ip(ip: ipaddress._BaseAddress) -> bool:
    return ip.is_private or ip.is_loopback or ip.is_link_local or (ip.version == 4 and ip in TAILSCALE)


def local_name(host: str) -> bool:
    """An address of this network (or Tailscale's) by its look alone: an IP of those, a name without a dot, or one
    of their name endings."""
    try:
        return _local_ip(ipaddress.ip_address(host.strip("[]")))
    except ValueError:
        h = host.lower()
        return h == "localhost" or "." not in h or h.endswith(LOCAL_NAMES)


def reaches_out(address: str) -> bool:
    """The address leads out of this network: some address its name resolves to is a public one (a name that does
    not resolve is left to the fetch to report)."""
    host = urllib.parse.urlsplit(address).hostname or ""
    if local_name(host):
        return False
    try:
        return any(not _local_ip(ipaddress.ip_address(i[4][0].split("%")[0])) for i in socket.getaddrinfo(host, None))
    except (OSError, ValueError):
        return False


class Remote:
    def __init__(self, address: str, cookie: str = ""):
        a = address.strip().rstrip("/")
        if not a.startswith(("http://", "https://")):  # https outside this network: root's password and the library cross it
            host = urllib.parse.urlsplit("//" + a).hostname or ""
            a = ("http://" if local_name(host) else "https://") + a
        self.address, self.cookie = a, cookie
        self.reached = False

    def reach(self) -> None:
        """Something answers at the address: tried once, briefly, before the first request (not through a proxy,
        which answers for any address)."""
        if self.reached:
            return
        u = urllib.parse.urlsplit(self.address)
        host = u.hostname or ""
        if urllib.request.getproxies().get(u.scheme) and not urllib.request.proxy_bypass(host):
            self.reached = True
            return
        try:
            socket.create_connection((host, u.port or (443 if u.scheme == "https" else 80)), timeout=CONNECT).close()
        except (OSError, ValueError):
            raise Unreachable(f"Nothing answers at {self.address}. Check the address, and that the other ComfyShelf "
                              "is running.") from None
        self.reached = True

    def check_secure(self) -> None:
        """Plain http only inside this network: the password, the session and the database would cross it unread."""
        if self.address.startswith("http://") and reaches_out(self.address):
            raise Unreachable("This address is outside your network, so the import needs https://. Without it, root's "
                              "password and the whole library would cross the internet unencrypted.")

    def _open(self, path: str, data: bytes | None = None, headers: dict | None = None, timeout: float = TIMEOUT,
              unauthorized: str = "The other ComfyShelf asks to sign in again. Check root's password there."):
        self.reach()
        h = {"Accept": "application/json", **(headers or {})}
        if self.cookie:
            h["Cookie"] = self.cookie
        if data is not None:
            h["Content-Type"] = "application/json"
        req = urllib.request.Request(self.address + path, data=data, headers=h)
        try:
            return urllib.request.urlopen(req, timeout=timeout)
        except urllib.error.HTTPError as e:
            if e.code == 401:
                raise Unreachable(unauthorized) from None
            if e.code == 403:
                raise Unreachable("The other ComfyShelf refused. Its page must be open to this machine's network "
                                  "(Settings, Access, Reach), and the password must be root's.") from None
            if e.code == 404 and path.startswith("/api/export"):
                raise Unreachable("The other ComfyShelf is too old to be imported. Update it, then try again.") from None
            raise Unreachable(f"The other ComfyShelf answered with an error ({e.code}).") from None
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            raise Unreachable(f"The other ComfyShelf did not answer at {self.address}. Check the address, and that it is running.") from e

    def sign_in(self, password: str) -> str:
        """Root's session there, kept for the fetch (its cookie)."""
        body = json.dumps({"name": "root", "password": password}).encode()
        r = self._open("/api/access/sign-in", body, unauthorized="Root's password for the other ComfyShelf is wrong.")
        cookies = [v.split(";", 1)[0] for k, v in r.headers.items() if k.lower() == "set-cookie"]
        self.cookie = "; ".join(cookies)
        return self.cookie

    def json(self, path: str, **params) -> dict:
        q = ("?" + urllib.parse.urlencode(params)) if params else ""
        with self._open(path + q) as r:
            return json.load(r)

    def summary(self) -> dict:
        """What it holds; the first request after signing in (none without a password: a ComfyShelf whose root has
        none answers as root)."""
        with self._open("/api/export/summary", unauthorized="The other ComfyShelf has a root password. Enter it to check.") as r:
            return json.load(r)

    def files(self, kind: str) -> list[dict]:
        return self.json("/api/export/files", kind=kind)["files"]

    def database(self, dest: Path) -> Path:
        with self._open("/api/export/database", timeout=600) as r, dest.open("wb") as f:
            while block := r.read(CHUNK):
                f.write(block)
        return dest

    def file(self, kind: str, path: str, dest: Path, progress=lambda n: None) -> None:
        """One file into dest, going on from what dest has already (an interrupted fetch)."""
        have = dest.stat().st_size if dest.exists() else 0
        q = "?" + urllib.parse.urlencode({"kind": kind, "path": path})
        with self._open("/api/export/file" + q, headers={"Range": f"bytes={have}-"} if have else None, timeout=600) as r:
            mode = "ab" if have and r.status == 206 else "wb"
            if mode == "wb" and have:
                progress(-have)  # the other side sent the whole file again
            with dest.open(mode) as f:
                while block := r.read(CHUNK):
                    f.write(block)
                    progress(len(block))
