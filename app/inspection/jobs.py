"""Inspect's window and its jobs: what can run here and what each user picked last (info), the models' downloads,
and one engine job per image with every chosen checker (submit). What the jobs found is read when they end
(app/listeners/inspections.py)."""
from __future__ import annotations

import json
import uuid
from collections import Counter
from pathlib import Path

from .. import comfy, db, manager, prefs, sending, users, workflow
from ..generate import GenError
from . import ALL, BY_ID, FAILED, Checker, Model, Result
from .fit import best, fit, hardware
from ..states import IMG

RULES = ("any", "all")
USES = ("auto", "on", "off")


# ---------------------------------------------------------------- each user's defaults
def _key() -> str:
    w = users.current()
    return f"inspect.defaults@{w.user['id'] if w else 0}"


def _last_key() -> str:
    w = users.current()
    return f"inspect.last@{w.user['id'] if w else 0}"


def last_run() -> dict | None:
    """What the request's user ran last ({rule, checkers: {id: {model, options}}}): the window starts from it. None:
    no run since their defaults were last saved."""
    r = db.connect().execute("SELECT value FROM settings WHERE key = ?", (_last_key(),)).fetchone()
    try:
        saved = json.loads(r["value"]) if r else None
    except ValueError:
        return None
    if not isinstance(saved, dict) or not isinstance(saved.get("checkers"), dict):
        return None
    out = {"rule": saved.get("rule") if saved.get("rule") in RULES else "any", "checkers": {}}
    for cid, d in saved["checkers"].items():
        c = BY_ID.get(cid)
        if c and isinstance(d, dict):
            model = d.get("model") if d.get("model") in [m.id for m in c.models] else None
            out["checkers"][cid] = {"model": model, "options": _clean_options(c, d.get("options") or {})}
    return out


def save_last(req: dict) -> None:
    """What the window starts from next time."""
    c, chosen = db.connect(), _chosen(req)
    db.set_setting(c, _last_key(), json.dumps({"rule": _rule(req), "checkers": {
        ch.id: {"model": m.id if m else None, "options": {k: v for k, v in opts.items() if k != "model"}} for ch, m, opts in chosen}}))
    c.commit()


def _clean_options(c: Checker, given: dict) -> dict:
    """A checker's options as given, each checked against what it may be; what is wrong or missing: its default."""
    out = {}
    for o in c.options:
        v = given.get(o.id, o.default) if isinstance(given, dict) else o.default
        if o.kind == "number":
            try:
                v = float(v)
                v = min(max(v, o.min if o.min is not None else v), o.max if o.max is not None else v)
                v = int(v) if float(o.default or 0).is_integer() and float(v).is_integer() else v
            except (TypeError, ValueError):
                v = o.default
        elif o.kind == "toggle":
            v = bool(v)
        elif o.kind == "choice":
            v = v if v in [x for x, _ in o.choices] else o.default
        else:
            v = str(v or "").strip()[:4000] or o.default
        out[o.id] = v
    return out


def defaults() -> dict:
    """What the request's user set in Tools > Inspect: {rule, checkers: {id: {use, model, options}}}."""
    r = db.connect().execute("SELECT value FROM settings WHERE key = ?", (_key(),)).fetchone()
    try:
        saved = json.loads(r["value"]) if r else {}
    except ValueError:
        saved = {}
    got = saved.get("checkers") or {}
    out = {"rule": saved.get("rule") if saved.get("rule") in RULES else "any", "checkers": {}}
    for c in ALL:
        mine = got.get(c.id) or {}
        model = mine.get("model") if mine.get("model") in [m.id for m in c.models] else None
        out["checkers"][c.id] = {"use": mine.get("use") if mine.get("use") in USES else "auto", "model": model,
                                 "options": _clean_options(c, mine.get("options") or {})}
    return out


def save_defaults(given: dict) -> dict:
    now = defaults()
    if given.get("rule") in RULES:
        now["rule"] = given["rule"]
    for cid, g in (given.get("checkers") or {}).items():
        c = BY_ID.get(cid)
        if not c or not isinstance(g, dict):
            continue
        d = now["checkers"][cid]
        if g.get("use") in USES:
            d["use"] = g["use"]
        if "model" in g:
            d["model"] = g["model"] if g["model"] in [m.id for m in c.models] else None
        if isinstance(g.get("options"), dict):
            d["options"] = _clean_options(c, {**d["options"], **g["options"]})
    c = db.connect()
    db.set_setting(c, _key(), json.dumps(now))
    c.execute("DELETE FROM settings WHERE key = ?", (_last_key(),))  # new defaults: the window starts from them again
    c.commit()
    return now


# ---------------------------------------------------------------- the models
def _root() -> Path:
    return manager._models_root()


def _dest(m: Model, name: str) -> Path:
    return _root().joinpath(*m.folder.split("/"), *name.split("/"))


def installed(m: Model) -> bool:
    """Every file of the model in the models folder, at its size."""
    return all(_dest(m, f.name).is_file() and (not f.size or _dest(m, f.name).stat().st_size == f.size) for f in m.files)


def _downloads(m: Model) -> list:
    """The model's files' downloads in the downloads list: each file's latest (one tried again is that one)."""
    latest: dict[tuple[str, str], object] = {}
    for d in sorted(manager.downloads.values(), key=lambda d: d.started):
        if any(d.folder == "/".join([m.folder, *f.name.split("/")[:-1]]) and d.filename == f.name.split("/")[-1] for f in m.files):
            latest[(d.folder, d.filename)] = d
    return list(latest.values())


def progress(m: Model) -> dict | None:
    """The model's download, while one runs or after it failed: {done, total, state, error}. None when none does (it
    ended well: the model is installed). A file of no known size counts its download's (what the site said)."""
    ds = _downloads(m)
    live = [d for d in ds if d.state in ("queued", "downloading", "paused")]
    failed = next((d for d in ds if d.state == "failed"), None)
    if not live and not failed:
        return None
    sizes = {(d.folder, d.filename): d.total for d in ds}
    total = sum(f.size or sizes.get(("/".join([m.folder, *f.name.split("/")[:-1]]), f.name.split("/")[-1]), 0) for f in m.files)
    return {"done": sum(d.done for d in ds), "total": total, "state": "downloading" if live else "failed",
            "error": failed.error if failed and not live else None}


def download(cid: str, mid: str) -> dict:
    """Start downloading the files the model lacks (each one a download in the downloads list)."""
    c = BY_ID.get(cid)
    m = next((x for x in (c.models if c else ()) if x.id == mid), None)
    if not m:
        raise GenError("There is no such model.")
    busy = {(d.folder, d.filename) for d in _downloads(m) if d.state in ("queued", "downloading")}
    for f in m.files:
        dest = _dest(m, f.name)
        folder = "/".join([m.folder, *f.name.split("/")[:-1]])
        name = f.name.split("/")[-1]
        if (dest.is_file() and (not f.size or dest.stat().st_size == f.size)) or (folder, name) in busy:
            continue
        if dest.is_file():  # a file of another size: a version that is not this one
            dest.unlink()
        manager.start_download(f.url, folder, name)
    return progress(m) or {"done": m.size, "total": m.size, "state": "done", "error": None}


def switch(cid: str, on: bool) -> None:
    """A checker with a container of its own installed and started, or stopped (root)."""
    c = BY_ID.get(cid)
    if not c or not c.switch:
        raise GenError("This checker is not installed separately.")
    c.switch(on)


# ---------------------------------------------------------------- the window
def _slow_ok() -> bool:
    return bool(prefs.get("inspect.engine.slow"))


def info(client: comfy.Client) -> dict:
    """What the window and Tools > Inspect show: the engine's hardware, each checker with its models (whether each
    runs here, why not, whether it is downloaded) and options, and which are picked: the user's defaults, Auto
    being the best for this hardware."""
    hw, slow = hardware(client), _slow_ok()
    mine = defaults()
    picks = best(hw, slow)
    try:
        lacking = {n for c in ALL for n in c.nodes if client.node(n, 0) is None}
        engine = {"ok": True, "error": None}
    except comfy.ComfyError as e:
        lacking, engine = set(), {"ok": False, "error": str(e)}
    out = []
    for c in ALL:
        d = mine["checkers"][c.id]
        model = d["model"] or picks.get(c.id) or (c.models[0].id if c.models else None)
        models = [{"id": m.id, "label": m.label, "size": m.size, "page": m.page, "licence": m.licence, "installed": installed(m),
                   "download": progress(m), **{k: v for k, v in fit(c, m, hw, slow).items() if k != "device"}} for m in c.models]
        f = fit(c, next((m for m in c.models if m.id == model), None), hw, slow)
        use = d["use"]
        picked = f["ok"] and (use == "on" or (use == "auto" and c.id in picks))
        out.append({"id": c.id, "label": c.label, "finds": c.finds, "family": c.family, "lost": c.lost, "unavailable": c.unavailable,
                    "ok": f["ok"], "slow": f["slow"], "why": f["why"], "use": use, "picked": picked, "model": model, "models": models,
                    "options": [{"id": o.id, "label": o.label, "kind": o.kind, "default": o.default, "value": d["options"][o.id],
                                 "choices": [{"value": v, "label": lab} for v, lab in o.choices], "min": o.min, "max": o.max, "step": o.step,
                                 "hint": o.hint, "tip": o.tip} for o in c.options if not (o.id == "model")],
                    "gates": c.gates, "engine_lacks": sorted(n for n in c.nodes if n in lacking),
                    "install": c.install() if c.install else None})
    w = users.current()
    return {"hardware": hw, "slow": slow, "root": w is None or w.root, "may_download": users.may_download(),
            "engine": engine, "rule": mine["rule"], "checkers": out, "last": last_run()}


# ---------------------------------------------------------------- the jobs
def plan(req: dict, client: comfy.Client) -> tuple[list[dict], str]:
    """The checkers asked for, each checked: [{checker, model, options, device}], and the rule. A checker that cannot
    run here, a model not downloaded, or an engine without the nodes: a GenError saying so."""
    hw, slow = hardware(client), _slow_ok()
    out = []
    for c, m, options in _chosen(req):
        f = fit(c, m, hw, slow)
        if not f["ok"]:
            raise GenError(f"{c.label} cannot run here. {f['why']}")
        if m and not installed(m):
            raise GenError(f"{c.label} needs {m.label}, which is not downloaded yet.")
        if any(client.node(n, 0) is None for n in c.nodes):
            raise GenError("The engine is older than ComfyShelf and lacks the checkers. Run ./shelf up to rebuild it.")
        out.append({"checker": c, "model": m, "options": options, "device": f["device"]})
    return out, _rule(req)


def _rule(req: dict) -> str:
    return req.get("rule") if req.get("rule") in RULES else "any"


def _chosen(req: dict) -> list[tuple[Checker, Model | None, dict]]:
    """The checkers a request asks for, each with its model and options. No engine is asked."""
    out: dict[str, tuple] = {}
    for x in req.get("checkers") or []:
        c = BY_ID.get(x.get("id")) if isinstance(x, dict) else None
        if not c or c.id in out:
            continue
        m = next((m for m in c.models if m.id == x.get("model")), c.models[0] if c.models else None)
        opts = _clean_options(c, x.get("options") or {})
        if c.models and len(c.models) > 1:
            opts["model"] = m.id
        out[c.id] = (c, m, opts)
    if not out:
        raise GenError("Pick at least one checker.")
    return list(out.values())


def _wanted(req: dict) -> dict[str, str]:
    """The settings each checker asked for runs with, as a result keeps them: {checker: settings}."""
    from .store import settings_of
    return {c.id: settings_of(m.id if m else None, opts) for c, m, opts in _chosen(req)}


def _looked(c, ids: list[int], wanted: dict[str, str]) -> dict[int, dict[str, str | None]]:
    """What the checkers asked for did on these images already: {image: {checker: the settings it looked with}}. One
    that could not look has not looked: it is not here."""
    out: dict[int, dict] = {}
    for i in range(0, len(ids), 500):
        part = ids[i:i + 500]
        for r in c.execute(f"""SELECT i.id, x.checker, x.settings FROM images i JOIN inspections x ON x.sha256 = i.sha256 AND x.profile = i.profile
                               WHERE i.profile = ? AND i.id IN ({','.join('?' * len(part))}) AND x.verdict != '{FAILED}' AND x.checker IN ({','.join('?' * len(wanted))})""",
                           (users.profile_id(), *part, *wanted)):
            out.setdefault(r["id"], {})[r["checker"]] = r["settings"]
    return out


def asks(c, ids: list[int], req: dict) -> dict | None:
    """The one question for a whole run, before anything is queued: some of these images were looked at with other
    settings, or before settings were kept (unknown). {images, unknown, checkers}, None: nothing to ask."""
    if req.get("again") is not None:
        return None
    wanted, images, unknown, by = _wanted(req), 0, 0, set()
    for had in _looked(c, ids, wanted).values():
        other = [k for k, was in had.items() if was != wanted[k]]
        images += bool(other)
        unknown += bool(other) and all(had[k] is None for k in other)
        by.update(BY_ID[k].label for k in other)
    return {"images": images, "unknown": unknown, "checkers": sorted(by)} if images else None


def build(plan_: list[dict], image: str, prompt: str) -> tuple[dict, dict]:
    """One image's job: the image, a counts node when a checker is to skip images without people (or counts was
    asked for), and each checker's nodes. (graph, {output node id: {checker, model, options}})."""
    g = {"image": {"class_type": "LoadImage", "inputs": {"image": image}, "_meta": {"title": "Image", "in": "Inspect"}}}  # in: the Queue's name for it
    img = ["image", 0]
    outs: dict = {}
    counts = next((p for p in plan_ if p["checker"].id == "counts"), None)
    gate_wanted = any(p["checker"].gates and p["options"].get("people_only") for p in plan_)
    gate = None
    if counts or gate_wanted:
        cnt = counts or {"checker": BY_ID["counts"], "model": BY_ID["counts"].models[0], "options": {}, "device": "cpu"}
        if not installed(cnt["model"]):
            raise GenError("Only images with people needs the people detector of Counts, which is not downloaded yet.")
        key = cnt["checker"].build(g, "counts", img, cnt["model"].folder, cnt["options"], cnt["device"], None, prompt)
        gate = [key, 0]
        if counts:
            outs[key] = {"checker": "counts", "model": cnt["model"].id, "options": cnt["options"]}
    for p in plan_:
        c = p["checker"]
        if c.id == "counts":
            continue
        key = c.build(g, f"check-{c.id}", img, p["model"].folder if p["model"] else "", p["options"], p["device"],
                      gate if c.gates and p["options"].get("people_only") else None, prompt)
        outs[key] = {"checker": c.id, "model": p["model"].id if p["model"] else None, "options": p["options"]}
    return g, outs


def submit(c, ids: list[int], req: dict, client: comfy.Client) -> dict:
    """Queue one job per image (or a few images: side.per_job) with the checkers asked for that have not looked at it
    yet. A checker that looked at an image with the same settings is left out for it (its result stands); one that
    looked with other settings runs again when req["again"] says so (asks() is the question). An image with nothing
    left to run is counted as checked; one whose same job is queued, as queued.
    {sent (images), queued, checked, failed, why, prompt_ids}"""
    p, rule = plan(req, client)
    out = {"sent": 0, "queued": 0, "checked": 0, "failed": 0, "prompt_ids": []}
    reasons: Counter = Counter()
    jobs, seen = [], set()
    P, wanted = users.profile_id(), _wanted(req)
    looked = _looked(c, ids, wanted)
    todo: dict[int, list[dict]] = {}  # each image's checkers still to run
    for iid in ids:
        had = looked.get(iid, {})
        todo[iid] = [x for x in p if (k := x["checker"].id) not in had or (had[k] != wanted[k] and req.get("again"))]
    for iid in ids:
        r = c.execute(f"SELECT * FROM images WHERE id=? AND missing != {IMG.QUEUED} AND profile = {P}", (iid,)).fetchone()  # a queued one has no file
        try:
            if not r:
                raise GenError("The file was not found.")
            path = Path(r["path"])
            if not path.exists():
                raise GenError("The file was not found. Rescan the library.")
            name = f"shelf-{r['sha256'][:16]}{path.suffix.lower() or '.png'}"
            if not todo.get(iid):  # every checker asked for has looked at it: its results stand
                out["checked"] += 1
                continue
            graph, outs = build(todo[iid], name, r["positive"] or "")
        except GenError as e:
            out["failed"] += 1
            reasons[str(e)] += 1
            continue
        sig = _signature(graph, outs)
        if sig in seen or _waiting(c, sig):  # the same check waiting already (a finished one's results are in: todo above)
            out["queued"] += 1
            continue
        seen.add(sig)
        jobs.append((r, path, name, graph, outs))
    out["why"] = dict(reasons)
    front, batch = bool(req.get("front")), req.get("batch") or uuid.uuid4().hex
    from .. import side
    groups = _grouped(jobs, side.per_job())
    send = []
    for group in groups:
        graph, items, subs, inputs = {}, [], [], []
        for n, (r, path, name, one, outs) in enumerate(group):
            pre = f"{n}." if len(group) > 1 else ""  # each image's nodes apart in the job's graph
            graph.update(_prefixed(one, pre))
            items.append([r["sha256"], {pre + key: v for key, v in outs.items()}])
            subs.append((_signature(one, outs), r["id"]))  # each image's own: what a later run compares
            inputs.append((str(path), name))
        job = (items[0][0], P, json.dumps(items[0][1]), rule, json.dumps(items) if len(items) > 1 else None)

        def also(pid, job=job):
            c.execute("INSERT OR REPLACE INTO inspect_jobs (prompt_id, sha256, profile, checkers, rule, items) VALUES (?,?,?,?,?,?)", (pid, *job))
        send.append(sending.Job(graph, *subs[0][:1], "inspect", subs[0][1], "Inspect", inputs=inputs, lane=side.LANE if _quick(group[0][4]) else side.INSPECT,
                                also=also, more=subs[1:], twice=True))  # (what is waiting already was left out above)
    ids, _ = sending.queue(c, send, front, batch)
    out["prompt_ids"], out["sent"] = list(ids.values()), sum(len(g) for g in groups)
    return out


def _waiting(c, sig: str) -> bool:
    """The same check is in the queue, not finished. (A finished one is not counted, unlike a generation's: its
    results are stored as it ends, and whether they stand is what the checkers' settings decide.)"""
    return c.execute("""SELECT 1 FROM submissions s JOIN queue j ON j.id = s.prompt_id
                        WHERE j.profile = ? AND s.gen_sig = ? AND s.status = 'queued' LIMIT 1""", (users.profile_id(), sig)).fetchone() is not None


def _signature(graph: dict, outs: dict) -> str:
    """An Inspect job's fingerprint: its graph, and the options its results are read with. Some options are applied
    to what a node found, not given to the node (each of Counts' confidences: it detects at the lowest of them), so
    the same graph with other options is another job."""
    import hashlib
    told = json.dumps(sorted((v["checker"], v.get("model"), json.dumps(v.get("options") or {}, sort_keys=True)) for v in outs.values()))
    return hashlib.sha256(f"{workflow.signature(graph)}|{told}".encode()).hexdigest()


SHOWN = 24  # images of a job the side panel lists (the rest are counted)


def _options(checker: Checker, given: dict) -> list[list[str]]:
    """A checker's settings as the job has them, for reading: [label, value]."""
    out = []
    for o in checker.options:
        v = given.get(o.id, o.default)
        if o.kind == "toggle":
            v = "on" if v else "off"
        elif o.kind == "choice":
            v = dict(o.choices).get(v, v)
        text = " ".join(str(v if v is not None else "").split())
        out.append([o.label, text if len(text) <= 90 else text[:87].rstrip() + "..."])
    return out


def detail(c, pid: str, run: dict | None = None) -> dict | None:
    """An Inspect job for the side panel: the rule, and each image it looks at (which image, its size) with each of
    its checkers: the model and settings it runs with, whether it waits, runs or is done, and what it found once it
    has. run: what the live connection saw of the job so far (monitor.run: the node at work, the nodes done, their
    answers). None: not one of Inspect's, or it ended and its record is gone."""
    j = c.execute("SELECT * FROM inspect_jobs WHERE prompt_id = ?", (pid,)).fetchone()
    q = c.execute("SELECT profile, state, graph FROM queue WHERE id = ?", (pid,)).fetchone()
    try:
        if j:
            items, profile, rule = (json.loads(j["items"]) if j["items"] else [[j["sha256"], json.loads(j["checkers"])]]), j["profile"], j["rule"]
        elif q:  # ended: its record is gone. What it looked at is in the job itself, and what it found is kept with the images
            items, profile, rule = _of_graph(c, json.loads(q["graph"]), q["profile"]), q["profile"], None
        else:
            return None
    except ValueError:
        return None
    if not items:
        return None
    over = bool(q) and q["state"] not in ("waiting", "running")
    run = run or {}
    at, done, answers = run.get("node"), set(run.get("done") or []), run.get("outputs") or {}
    images = []
    for sha, what in items[:SHOWN]:
        r = c.execute("SELECT id, path, width, height, duration, sha256 FROM images WHERE profile = ? AND sha256 = ? ORDER BY missing, id LIMIT 1",
                      (profile, sha)).fetchone()
        kept = {x["checker"]: x for x in c.execute("SELECT * FROM inspections WHERE sha256 = ? AND profile = ?", (sha, profile))} if over else {}
        checks = []
        for node, w in what.items():
            ch = BY_ID.get(w.get("checker"))
            if not ch:
                continue
            answer = ((answers.get(node) or {}).get("inspection") or [None])[0]
            state = "done" if answer is not None or node in done else "running" if node == at else "waiting"
            verdict, said, flaws = None, None, []
            if isinstance(answer, dict):
                if answer.get("error"):
                    verdict, said = FAILED, str(answer["error"])[:500]
                elif answer.get("skipped"):
                    verdict, said = "skipped", str(answer["skipped"])[:500]
                else:
                    try:
                        found = ch.read(answer, w.get("options") or {})
                        verdict, said = found.verdict, (found.text or "")[:1500]
                        flaws = list(found.flaws)
                    except Exception:  # noqa: BLE001 - an answer this checker cannot read: said when the job ends
                        pass
            if over and verdict is None and ch.id in kept:  # the job is over: what is kept with the image (this job's, or a later one's)
                k = kept[ch.id]
                state, verdict, said, flaws = "done", k["verdict"], (k["said"] or "")[:1500], json.loads(k["flaws"] or "[]")
                if not w.get("options") and k["settings"]:
                    was = json.loads(k["settings"])
                    w = {**w, "model": w.get("model") or was.get("model"), "options": was.get("options") or {}}
            elif over and verdict is None:
                state = "done"
            model = next((m.label for m in ch.models if m.id == w.get("model")), None)
            checks.append({"id": ch.id, "label": ch.label, "model": model, "state": state, "verdict": verdict, "said": said,
                           "flaws": flaws if verdict == "flagged" else [], "options": _options(ch, w.get("options") or {})})
        images.append({"id": r["id"] if r else None, "name": Path(r["path"]).name if r else None,
                       "thumb": db.media_url("thumb", r["id"], r["sha256"]) if r else None,
                       "width": r["width"] if r else None, "height": r["height"] if r else None,
                       "duration": r["duration"] if r and r["duration"] and r["duration"] > 0 else None, "checks": checks})
    return {"rule": rule, "images": images, "more": max(0, len(items) - len(images))}


def _of_graph(c, graph: dict, profile: int) -> list:
    """An Inspect job's images and checkers, read from the job itself ([[sha256, {node: {checker}}]], as its record
    held them): each image's nodes share the start of their ids, its picture is named after its content, and each
    checker's node names its checker."""
    by: dict[str, dict] = {}
    for nid, n in graph.items():
        pre = nid.rsplit(".", 1)[0] + "." if "." in nid else ""
        ins = n.get("inputs") or {}
        if n.get("class_type") == "LoadImage" and str(ins.get("image") or "").startswith("shelf-"):
            by.setdefault(pre, {"what": {}})["name"] = str(ins["image"])[len("shelf-"):].split(".")[0]
        elif isinstance(ins.get("checker"), str) and ins["checker"] in BY_ID:
            by.setdefault(pre, {"what": {}})["what"][nid] = {"checker": ins["checker"], "model": None, "options": {}}
    out = []
    for g in by.values():
        if not g.get("name") or not g["what"]:
            continue
        r = c.execute("SELECT sha256 FROM images WHERE profile = ? AND sha256 >= ? AND sha256 < ? LIMIT 1", (profile, g["name"], g["name"] + "g")).fetchone()
        order = {cid: i for i, cid in enumerate(BY_ID)}
        out.append([r[0] if r else g["name"], dict(sorted(g["what"].items(), key=lambda kv: order.get(kv[1]["checker"], 99)))])
    return out


def _quick(outs: dict) -> bool:
    """Counts alone: the side engines' while they run (side.py)."""
    return all(o["checker"] == "counts" for o in outs.values())


def _grouped(jobs: list, per: int) -> list[list]:
    """The images' jobs, `per` to a job, in their order; a job holds images of one lane only."""
    out: list[list] = []
    for j in jobs:
        if out and len(out[-1]) < per and _quick(out[-1][0][4]) == _quick(j[4]):
            out[-1].append(j)
        else:
            out.append([j])
    return out


def _prefixed(graph: dict, pre: str) -> dict:
    """A graph with every node's id, and every link to one, starting with pre."""
    if not pre:
        return graph
    def link(v):
        return [pre + v[0], v[1]] if isinstance(v, list) and len(v) == 2 and isinstance(v[0], str) and v[0] in graph else v
    return {pre + nid: {**node, "inputs": {k: link(v) for k, v in (node.get("inputs") or {}).items()}} for nid, node in graph.items()}


def finished(c, pid: str, outputs: dict, keep: bool = False) -> list[int] | None:
    """A job ended with these outputs: what each checker found, kept, and shown on the image. The ids of the
    space's images with that content, or None when the job was not Inspect's.
    keep: the job failed part of the way (what its checkers did find is kept all the same) and may be queued again:
    what it is for stays known, so that run's answers are read too."""
    j = c.execute("SELECT * FROM inspect_jobs WHERE prompt_id = ?", (pid,)).fetchone()
    if not j:
        return None
    from .store import save, show
    items = json.loads(j["items"]) if j["items"] else [[j["sha256"], json.loads(j["checkers"])]]  # several images to a job, or one
    for sha, checkers in items:
        for node, what in checkers.items():
            checker = BY_ID.get(what["checker"])
            answers = (outputs.get(node) or {}).get("inspection") or []
            if not checker or not answers:
                continue
            if answers[0].get("error"):  # it could not look (the engine's failing.py): said with the image, and run again next time
                save(c, sha, j["profile"], checker.id, what.get("model"), Result(FAILED, text=str(answers[0]["error"])[:500]), what.get("options") or {})
                continue
            save(c, sha, j["profile"], checker.id, what.get("model"), checker.read(answers[0], what.get("options") or {}), what.get("options") or {})
        show(c, sha, j["profile"], j["rule"])
    if not keep:
        c.execute("DELETE FROM inspect_jobs WHERE prompt_id = ?", (pid,))
    shas = [sha for sha, _ in items]
    return [r[0] for r in c.execute(f"SELECT id FROM images WHERE profile = ? AND sha256 IN ({','.join('?' * len(shas))})", (j["profile"], *shas))]
