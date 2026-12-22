"""HADM (Human Artifact Detection Models, Boston University and Adobe Research): a detector that draws a box around
each malformed face, torso, arm, leg, hand or foot (HADM-L), and around people with a part missing or one too many
(HADM-G). Its boxes say where a flaw is, so a fix could redraw just that part.

It runs in a container of its own (checkers/hadm), which root installs from Tools > Inspect (./shelf hadm on): it
needs an older detection stack than the engine. The project has no licence; it is fetched from its authors'
repository on the machine that uses it, and used as its README describes. Its weights come from its authors' links.
"""
from __future__ import annotations

import json
import os
import time
import urllib.request

from .. import Checker, File, Model, Needs, Option, Result
from ..flaws import known
from ... import shelf_token

NODE = "ShelfHADM"
URL = os.environ.get("HADM_URL", "http://127.0.0.1:8290")
DROPBOX = "https://www.dropbox.com/scl/fi/{}?rlkey={}&dl=1"
WEIGHTS = Model("hadm-weights", "HADM's weights", "hadm", (
    File(DROPBOX.format("zwasvod906x1akzinnj3i/HADM-L_0249999.pth", "bqz5517tm8yt8l6ngzne4xejx"), "HADM-L_0249999.pth"),
    File(DROPBOX.format("bzj1m8p4cvm2vg4mai6uj/HADM-G_0249999.pth", "813x6wraigivc6qx02aut9p2r"), "HADM-G_0249999.pth")),
    "https://github.com/wangkaihong/HADM", "none")
PART = {"face": "face", "torso": "body", "arm": "limbs", "leg": "limbs", "hand": "hands", "feet": "feet"}
_health: tuple[float, dict | None] = (0.0, None)


def health() -> dict | None:
    """What HADM's container says of itself ({ok, device, weights}), or None when it does not run (asked at most
    every five seconds)."""
    global _health
    if time.time() - _health[0] < 5:
        return _health[1]
    try:
        with urllib.request.urlopen(urllib.request.Request(URL + "/health", headers=shelf_token.headers()), timeout=2) as r:
            got = json.loads(r.read())
    except (OSError, ValueError):
        got = None
    _health = (time.time(), got)
    return got


def install() -> dict:
    if health():
        return {"state": "on", "error": None}
    from ... import manager
    try:
        st = manager.build_status()
    except manager.ManagerError:
        return {"state": "off", "error": None}
    if st.get("task") == "hadm" and st.get("running"):
        return {"state": "installing", "error": None}
    if st.get("task") == "hadm" and st.get("ok") is False:
        last = next((line for line in reversed(st.get("log") or []) if line.strip()), "")
        return {"state": "failed", "error": f"The build failed. {last}".strip()}
    return {"state": "off", "error": None}


def switch(on: bool) -> None:
    from ... import manager
    global _health
    manager.set_hadm(on)
    _health = (0.0, None)


def fits(hw: dict, slow_ok: bool) -> dict:
    h = health()
    if not h:
        return {"ok": False, "device": None, "slow": False, "why": "Not installed. Root installs it from its authors' repository. It has no licence."}
    slow = h.get("device") == "cpu"
    return {"ok": True, "device": h.get("device"), "slow": slow, "why": "It runs on the processor: tens of seconds per image." if slow else ""}


def build(g, key, image, folder, opts, device, gate, prompt=""):
    g[key] = {"class_type": NODE, "inputs": {"image": image, "parts": bool(opts.get("parts", True)), "limbs": bool(opts.get("limbs", True)),
                                            "threshold": float(opts.get("threshold") or 0.5), "checker": "hadm"}}
    return key


def read(answer: dict, opts: dict) -> Result:
    boxes = answer.get("boxes") or {}
    found, said = [], []
    parts = boxes.get("local") or []
    if parts:
        found += [PART.get(b["label"], "anatomy") for b in parts]
        said.append("Malformed: " + ", ".join(f"{b['label']} ({b['score']:.2f})" for b in parts) + ".")
    for b in boxes.get("global") or []:
        label = str(b["label"])
        what = label.rsplit(" ", 1)[-1]
        found.append(PART.get(what, "anatomy"))
        said.append(f"{'Missing' if 'missing' in label else 'Extra'} {what} ({b['score']:.2f}).")
    if not found:
        return Result("clean", text="No malformed, missing or extra body parts.")
    return Result("flagged", known(found), " ".join(said))


CHECKER = Checker(
    "hadm", "HADM", "boxes around malformed body parts", "detector", 10,
    needs=Needs(gpu_gb=8, cpu="fine"), models=(WEIGHTS,),
    options=(Option("parts", "Malformed parts", "toggle", True, tip='Marks parts drawn wrong, such as a twisted hand or a melted face.'),
             Option("limbs", "Missing or extra parts", "toggle", True, tip='Marks a missing or extra arm, leg, hand or finger.'),
             Option("threshold", "Confidence", "number", 0.5, min=0.1, max=0.95, step=0.05, tip='How sure the checker must be before it marks a flaw. Higher marks fewer, surer flaws.')),
    lost="Without it, flaws are named but not located, so they cannot be fixed automatically.",
    nodes=(NODE,), build=build, read=read, fits=fits, install=install, switch=switch)
