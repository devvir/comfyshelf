"""New ComfyUI jobs from an indexed image: settings changes, seed lists, and skipping duplicates.

A job is a duplicate when its graph signature (workflow.signature) matches
  - an indexed image, or
  - a job sent earlier that is still queued, or finished less than DONE_GRACE seconds ago
    (its image may not be scanned yet).
"""
from __future__ import annotations

import json
import random
import re
import time

from . import comfy, comfymeta, db, workflow

MAX_JOBS = 1000
DONE_GRACE = 30 * 60
SEED_MAX = 2**50


class GenError(Exception):
    pass


# ---------------------------------------------------------------- template
def template_row(c, image_id: int | None = None, prompt: str | None = None):
    """The image to start from: the given one, or the newest image of a prompt / alias group."""
    if image_id is not None:
        r = c.execute("SELECT * FROM images WHERE id=? AND graph_json IS NOT NULL", (image_id,)).fetchone()
    elif prompt:
        if prompt.startswith("alias:"):
            r = c.execute("""SELECT * FROM images WHERE missing=0 AND has_meta=1 AND graph_json IS NOT NULL AND prompt_hash IN
                             (SELECT hash FROM prompts WHERE alias=?) ORDER BY made_at DESC LIMIT 1""", (prompt[6:],)).fetchone()
        else:
            r = c.execute("""SELECT * FROM images WHERE missing=0 AND has_meta=1 AND graph_json IS NOT NULL AND prompt_hash=?
                             ORDER BY made_at DESC LIMIT 1""", (prompt,)).fetchone()
    else:
        r = None
    if not r:
        raise GenError("no image with a ComfyUI workflow found for that")
    return r


def task_row(client: comfy.Client, prompt_id: str) -> dict:
    """A ComfyUI task (running, queued or finished) as a template, like an image row."""
    graph = client.graph_of(prompt_id)
    if not graph:
        raise GenError("that task is no longer in ComfyUI")
    return {"id": None, "prompt_id": prompt_id, "graph_json": json.dumps(graph)}


def dmd2_from_options(opts: dict | None) -> str | None:
    return next((l for l in (opts or {}).get("loras", []) if workflow.DMD2.search(l)), None)


def template_info(row, client: comfy.Client) -> dict:
    graph = json.loads(row["graph_json"])
    sid = workflow.sampler_id(graph)
    meta = comfymeta.parse_graph(graph)
    d2 = workflow.dmd2_node(graph, sid)
    try:
        opts, err = client.options(), None
    except comfy.ComfyError as e:
        opts, err = None, str(e)
    loras = [{"name": l["short"], "file": l["name"], "strength": l.get("strength_model"), "dmd2": bool(workflow.DMD2.search(l["name"]))} for l in meta["loras"]]
    return {
        "image_id": row["id"], "thumb": db.media_url("thumb", row["id"], row["sha256"]) if row["id"] else None, "task_id": row["prompt_id"] if isinstance(row, dict) else None, "model_file": meta["model_file"], "model": meta["model"],
        "seed": meta["seed"], "cfg": meta["cfg"], "steps": meta["steps"], "sampler": meta["sampler"], "scheduler": meta["scheduler"],
        "positive": meta["positive"], "negative": meta["negative"], "prompt_hash": meta["prompt_hash"], "loras": loras,
        "has_dmd2": bool(d2), "can_change_model": workflow.loader_id(graph, sid) is not None, "denoise": meta["denoise"],
        "graph_nodes": len(graph),
        "dmd2_available": bool(d2) or bool(dmd2_from_options(opts)),
        "comfy": {"ok": opts is not None, "error": err, "url": client.url, **(opts or {})},
    }


# ---------------------------------------------------------------- seeds
def parse_seed_spec(spec: str) -> list[int]:
    """'1-100, 250, 300-305' -> seeds, in order, without repeats."""
    out, seen = [], set()
    for part in re.split(r"[,\s]+", spec.strip()):
        if not part:
            continue
        m = re.fullmatch(r"(\d+)(?:-(\d+))?", part)
        if not m:
            raise GenError(f"can't read seed '{part}': use numbers and ranges like 1-100, 250")
        a = int(m.group(1))
        b = int(m.group(2)) if m.group(2) else a
        if b < a:
            a, b = b, a
        if b - a + 1 + len(out) > MAX_JOBS * 10:
            raise GenError(f"too many seeds (at most {MAX_JOBS} jobs at once)")
        for s in range(a, b + 1):
            if s not in seen:
                seen.add(s)
                out.append(s)
    return out


def _taken(c, sigs: list[str]) -> tuple[set[str], set[str]]:
    """Which signatures already exist as images, and which are queued or recently done."""
    have, queued = set(), set()
    for i in range(0, len(sigs), 500):
        chunk = sigs[i:i + 500]
        q = ",".join("?" * len(chunk))
        have |= {r[0] for r in c.execute(f"SELECT gen_sig FROM images WHERE missing=0 AND gen_sig IN ({q})", chunk)}
        queued |= {r[0] for r in c.execute(f"""SELECT gen_sig FROM submissions WHERE gen_sig IN ({q})
                   AND (status='queued' OR (status='done' AND created > ?))""", chunk + [time.time() - DONE_GRACE])}
    return have, queued


def plan(c, row, req: dict, client: comfy.Client | None = None) -> dict:
    """Work out the jobs for a request; nothing is sent.

    req: model, cfg, steps, sampler, scheduler, dmd2 (None = keep), seed_mode ('list' | 'next' | 'random'),
         seed_spec (for 'list'), count (for 'next' and 'random')."""
    graph = json.loads(row["graph_json"])
    meta = comfymeta.parse_graph(graph)
    edits = {k: req.get(k) for k in ("model", "cfg", "steps", "sampler", "scheduler")}
    edits = {k: v for k, v in edits.items() if v not in (None, "")}
    if edits.get("model") == meta["model_file"]:
        edits.pop("model")
    if req.get("dmd2") is not None:
        sid = workflow.sampler_id(graph)
        has = workflow.dmd2_node(graph, sid) is not None
        if bool(req["dmd2"]) != has:
            edits["dmd2"] = bool(req["dmd2"])
            if edits["dmd2"]:
                if client is None:
                    raise GenError("adding DMD2 needs ComfyUI's LoRA list")
                edits["dmd2_lora"] = dmd2_from_options(client.options())
                if not edits["dmd2_lora"]:
                    raise GenError("no DMD2 LoRA found in ComfyUI's loras folder")
    try:
        workflow.build(graph, seed=0, **edits)  # fail early on an impossible edit
    except ValueError as e:
        raise GenError(str(e)) from None

    mode = req.get("seed_mode", "list")
    count = max(1, min(int(req.get("count") or 1), MAX_JOBS))
    send, exist, queued = [], [], []

    def check(seeds: list[int]) -> None:
        jobs = [(s, workflow.build(graph, seed=s, **edits)) for s in seeds]
        sigs = [workflow.signature(g) for _, g in jobs]
        have, q = _taken(c, sigs)
        batch_seen = {j["sig"] for j in send}
        for (s, g), sig in zip(jobs, sigs):
            if sig in have:
                exist.append(s)
            elif sig in q:
                queued.append(s)
            elif sig not in batch_seen:
                send.append({"seed": s, "graph": g, "sig": sig})
                batch_seen.add(sig)

    if mode == "same":
        check([meta["seed"] or 0])
    elif mode == "list":
        seeds = parse_seed_spec(req.get("seed_spec") or "")
        if not seeds:
            raise GenError("no seeds given")
        if len(seeds) > MAX_JOBS * 10:
            raise GenError("too many seeds")
        check(seeds)
        if len(send) > MAX_JOBS:
            raise GenError(f"{len(send)} new jobs: at most {MAX_JOBS} at once")
    elif mode in ("next", "random"):
        rnd = random.Random()
        nxt = (meta["seed"] or 0) + 1
        tried = 0
        while len(send) < count and tried < count * 50:
            need = count - len(send)
            if mode == "next":
                seeds = list(range(nxt, nxt + need))
                nxt += need
            else:
                seeds = [rnd.randrange(SEED_MAX) for _ in range(need)]
            tried += need
            check(seeds)
        send = send[:count]
    else:
        raise GenError(f"unknown seed mode {mode}")
    return {"send": send, "exist": exist, "queued": queued, "edits": {k: v for k, v in edits.items() if k != "dmd2_lora"}}


def submit(c, row, req: dict, client: comfy.Client) -> dict:
    p = plan(c, row, req, client)
    sent, ids, error = 0, [], None
    front = bool(req.get("front"))
    # each job sent to the front goes ahead of the previous ones: send in reverse to keep the seed order
    for job in (reversed(p["send"]) if front else p["send"]):
        try:
            pid = client.queue_prompt(job["graph"], front=front)
        except comfy.ComfyError as e:
            error = str(e)
            break
        c.execute("INSERT INTO submissions(prompt_id, gen_sig, source_id, seed, created) VALUES (?,?,?,?,?)",
                  (pid, job["sig"], row["id"], job["seed"], time.time()))
        c.commit()
        sent += 1
        ids.append(pid)
    return {"sent": sent, "skipped_existing": len(p["exist"]), "skipped_queued": len(p["queued"]),
            "not_sent": len(p["send"]) - sent, "prompt_ids": ids, "error": error}


def refresh(c, client: comfy.Client) -> dict:
    """Update our submissions from ComfyUI's queue and history. Returns queue sizes and how many just finished."""
    running, pending = client.queue()
    in_queue = running | pending
    running_id = next(iter(running), None)
    finished = 0
    for r in c.execute("SELECT id, prompt_id FROM submissions WHERE status='queued'").fetchall():
        if r["prompt_id"] in in_queue:
            continue
        h = client.history(r["prompt_id"])
        if h is None:
            c.execute("UPDATE submissions SET status='error', error='removed from the queue' WHERE id=?", (r["id"],))
            continue
        status = (h.get("status") or {}).get("status_str", "success")
        if status == "error":
            msgs = [m[1].get("exception_message") for m in (h.get("status") or {}).get("messages", []) if isinstance(m, list) and len(m) > 1 and isinstance(m[1], dict)]
            c.execute("UPDATE submissions SET status='error', error=? WHERE id=?", ("; ".join(x for x in msgs if x) or "failed", r["id"]))
        else:
            c.execute("UPDATE submissions SET status='done' WHERE id=?", (r["id"],))
            finished += 1
    c.commit()
    ours = c.execute("SELECT COUNT(*) FROM submissions WHERE status='queued'").fetchone()[0]
    failed = c.execute("SELECT COUNT(*) FROM submissions WHERE status='error' AND created > ?", (time.time() - 86400,)).fetchone()[0]
    return {"running": len(running), "pending": len(pending), "running_id": running_id, "ours": ours, "finished_now": finished, "failed_24h": failed}
