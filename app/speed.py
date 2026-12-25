"""Every card on one job (Speed): experimental, off until root turns it on (Settings, ComfyUI, Several cards).

A machine with several cards has an engine for each card, so as many jobs run at once as there are cards. A job that
is alone in the queue can use one card only that way. With Speed on, such a job is given to one more engine, which
sees every card, with ComfyUI's MultiGPU CFG Split node put before its sampler: the node works the two halves of each
step (with the prompt, and without it) on two cards at once. That only helps a job whose CFG is above 1.

The rules, each of them needed for the job to gain anything:

- nothing is running, and exactly one job waits (with more, a job for each card finishes the queue sooner);
- the job has a sampler with CFG above 1, is not kept for one card (Run on), and was not already tried on a card
  after running out of memory;
- the job is expected to run longer than the setting says (the cards' engines let go of their models first and load
  them again afterwards, which costs seconds), or nothing is known yet of how long it takes;
- the cards are of one kind, and the engine that sees them all answers and has the node.

Before the job is sent, the cards' own engines free their memory. When it ends, the engine that ran it frees its own.
The file such a job saves is described without the node (unsplit), so it is the same image, with the same
signature, as the one a single card makes.

ComfyUI's documentation lists matching NVIDIA cards for this node. Whether it works on other makers' cards is found
by trying: a job the engine refuses or fails for its own reasons runs on one card the next time round."""
from __future__ import annotations

import json
import logging
import time

from . import comfy, dispatch, engines, prefs

NODE = "MultiGPU_WorkUnits"            # ComfyUI's own node (MultiGPU CFG Split): model in, model out, max_gpus
SAMPLERS = ("KSampler", "KSamplerAdvanced")
PREFIX = "cs-every-"                   # the ids of the nodes put in
SERVICE = "engine-all"                 # the engine's Docker service (./shelf writes it; the builder starts and stops it)
log = logging.getLogger("comfyshelf.speed")

_not_before = 0.0   # after a job the engine would not take: no other try until then
_asked = 0.0        # when the builder was last asked to start or stop the engine


def split(graph: dict, cards: int) -> dict | None:
    """The workflow with the node before each sampler whose CFG is above 1: the model the sampler was given goes
    through the node. None when no sampler gains (CFG 1, or a sampler we do not know)."""
    out, n = dict(graph), 0
    for k, node in graph.items():
        ins = node.get("inputs") if isinstance(node, dict) else None
        if not isinstance(ins, dict) or node.get("class_type") not in SAMPLERS:
            continue
        cfg, model = ins.get("cfg"), ins.get("model")
        if not isinstance(cfg, (int, float)) or isinstance(cfg, bool) or cfg <= 1 or not (isinstance(model, list) and len(model) == 2):
            continue
        nid = f"{PREFIX}{n}"
        out[nid] = {"class_type": NODE, "inputs": {"model": model, "max_gpus": cards}}
        out[k] = {**node, "inputs": {**ins, "model": [nid, 0]}}
        n += 1
    return out if n else None


def unsplit(graph: dict) -> dict:
    """A workflow as it is without the node: what used the node's model uses the model the node was given. A file
    saved by a job on every card is described by this (arrival.py)."""
    gone = {k: n["inputs"]["model"] for k, n in graph.items()
            if isinstance(n, dict) and n.get("class_type") == NODE and isinstance((n.get("inputs") or {}).get("model"), list)}
    if not gone:
        return graph
    out = {}
    for k, n in graph.items():
        if k in gone:
            continue
        ins = n.get("inputs") if isinstance(n, dict) else None
        if isinstance(ins, dict) and any(isinstance(v, list) and len(v) == 2 and str(v[0]) in gone for v in ins.values()):
            n = {**n, "inputs": {key: gone[str(v[0])] if isinstance(v, list) and len(v) == 2 and str(v[0]) in gone else v for key, v in ins.items()}}
        out[k] = n
    return out


def on() -> bool:
    return bool(prefs.now().comfy.cards.speed)


def state(all_: engines.Engines) -> tuple[bool, str | None]:
    """Can a job be given every card now, and when not, why (a sentence for root)."""
    if len(all_) < 2:
        return False, "This machine has one card."
    if all_.shared is None:
        return False, "ComfyShelf was started without an engine for every card. Run ./shelf on the server."
    if engines.mixed():
        return False, "The cards are of different kinds. Every card on one job needs cards of one kind."
    try:
        info = all_.shared.client.object_info(cache_s=60)
    except comfy.ComfyError:
        return False, "The engine for every card is not running."
    if NODE not in info:
        return False, "This ComfyUI release has no MultiGPU CFG Split node."
    return True, None


def keep(all_: engines.Engines) -> None:
    """The engine for every card runs while Speed is on, and is stopped while it is off: the builder is asked, at
    most once a minute, from the queue's worker (never from a request)."""
    global _asked
    shared = all_.shared
    if shared is None or all_ is not engines.machine or time.time() - _asked < 60:
        return
    try:
        shared.client.get("/system_stats", cache_s=20)
        up = True
    except Exception:  # noqa: BLE001 - not answering
        up = False
    if up == on():
        return
    _asked = time.time()
    from . import manager
    try:
        manager.engine("start" if on() else "stop", SERVICE)
    except manager.ManagerError as e:
        log.warning("the engine for every card: %s", e)


def take(c, all_: engines.Engines) -> bool:
    """Give the one waiting job every card, when the rules above hold. True: it runs there now."""
    global _not_before
    from . import jobqueue, queue
    shared = all_.shared
    if shared is None or not on() or time.time() < _not_before:
        return False
    with jobqueue._lock:
        if jobqueue.on_hold(c) or jobqueue.running_jobs(c):
            return False
        rows = [dict(r) for r in c.execute("SELECT * FROM queue WHERE state = 'waiting' ORDER BY position, created_at LIMIT 2")]
    if len(rows) != 1 or rows[0]["pin"] or rows[0]["retried"] or rows[0]["engine"]:
        return False
    row = rows[0]
    graph = split(json.loads(row["graph"]), len(all_))
    if graph is None or not state(all_)[0]:
        return False
    expected = queue.Estimator(c).seconds(queue._what(c, row["id"])["key"])
    if expected is not None and expected < prefs.now().comfy.cards.speed_after:
        return False
    with jobqueue._lock:
        if not c.execute("UPDATE queue SET engine = ? WHERE id = ? AND state = 'waiting' AND engine IS NULL", (engines.SHARED, row["id"])).rowcount:
            return False
        c.commit()
    for e in all_:  # the cards' own engines let go of their models: the cards are this job's
        free(e)
        e.models = frozenset()
    try:
        from . import shelf
        shelf.resolve(shared.client, graph)  # a file moved since the job was queued: found under its name
        jobqueue.hand_in(c, row, shared.client)  # its pictures, to this engine
        shared.client.queue_prompt(graph, prompt_id=row["id"], extra=jobqueue._handed(c, row))
    except comfy.ComfyError as e:  # refused, or not there: the job is any card's again, and this is left alone for a while
        log.warning("a job for every card was not taken: %s", e)
        _not_before = time.time() + 300
        with jobqueue._lock:
            c.execute("UPDATE queue SET engine = NULL WHERE id = ? AND state = 'waiting'", (row["id"],))
            c.commit()
        return False
    if not jobqueue._started(c, {**row, "why": dispatch.EVERY}, shared):  # cancelled while it was being sent
        try:
            shared.client.interrupt(row["id"])
        except comfy.ComfyError:
            pass
    return True


def free(eng: engines.Engine) -> None:
    """An engine lets go of its loaded models, and the memory they took on the card and in the machine."""
    try:
        eng.client._req("POST", "/free", {"unload_models": True, "free_memory": True})
    except comfy.ComfyError:
        pass


def failed(why: str | None) -> None:
    """A job on every card failed for the engine's own reasons: jobs run on one card for a while."""
    global _not_before
    _not_before = time.time() + 300
    log.warning("a job on every card failed: %s", why)
