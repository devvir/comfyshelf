"""Other ComfyShelf servers on this network, offered on the import's page: the machines of this computer's network
(its /24) whose page port answers as a ComfyShelf. Every address is tried at once, briefly, so the whole network
takes a few seconds. Inside Docker Desktop the network seen is its virtual machine's, and nothing is found."""
from __future__ import annotations

import ipaddress
import json
import os
import socket
import urllib.request
from concurrent.futures import ThreadPoolExecutor, wait

TRY = 0.6      # seconds an address has to accept a connection
ASK = 2.0      # seconds a found server has to say it is a ComfyShelf
NAME = 1.0     # seconds for the names of the ones found
_direct = urllib.request.build_opener(urllib.request.ProxyHandler({}))  # this network's machines, never through a proxy


def own_port() -> int:
    return int(os.environ.get("WEB_PORT", "8865"))


def ports() -> list[int]:
    """The page port this install uses, and the usual one: another install most likely uses one of them."""
    return sorted({own_port(), 8865})


def own_ip() -> str | None:
    """This computer's address on its network: the one its default route leaves from (no packet is sent)."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("192.0.2.1", 9))
            return s.getsockname()[0]
    except OSError:
        return None


def _accepts(ip: str, port: int) -> bool:
    try:
        socket.create_connection((ip, port), timeout=TRY).close()
        return True
    except OSError:
        return False


def _is_shelf(address: str) -> bool:
    try:
        with _direct.open(address + "/api/access", timeout=ASK) as r:
            body = json.load(r)
        return isinstance(body, dict) and {"protected", "level", "signed_in"} <= body.keys()
    except (OSError, ValueError):
        return False


def _name(ip: str) -> str:
    return socket.gethostbyaddr(ip)[0].split(".")[0]


def find() -> list[dict]:
    """[{address, name}] of the ComfyShelf servers found, this one left out; [] off a private network."""
    me = own_ip()
    if not me or not ipaddress.ip_address(me).is_private:
        return []
    net = ipaddress.ip_network(f"{me}/24", strict=False)
    tries = [(str(ip), port) for ip in net.hosts() for port in ports() if (str(ip), port) != (me, own_port())]
    with ThreadPoolExecutor(max_workers=128) as pool:
        open_ = [t for t, ok in zip(tries, pool.map(lambda t: _accepts(*t), tries)) if ok]
        found = [(ip, port) for (ip, port), ok in zip(open_, pool.map(lambda t: _is_shelf(f"http://{t[0]}:{t[1]}"), open_)) if ok]
        names = {ip: pool.submit(_name, ip) for ip, _ in found}
        wait(names.values(), timeout=NAME)
    out = []
    for ip, port in found:
        f = names[ip]
        name = f.result() if f.done() and not f.exception() else ""
        out.append({"address": f"http://{ip}:{port}", "name": name})
    return sorted(out, key=lambda x: ipaddress.ip_address(x["address"][7:].rsplit(":", 1)[0]))
