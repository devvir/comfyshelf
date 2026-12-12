"""Automatic enhancement of good candidates (gear > Auto enhance). Each new image, once scored, is judged:
stars (yours, else predicted from the aesthetic score), aesthetic and prompt match against the minimums; in a
New task batch, only the best N or top % pass, once the batch is done. One that passes gets its enhancement
queued with this page's own settings (enhance.profile("auto")); in a dry run it is only marked. Every decision
is kept with its reason (the auto table), for the gallery's Auto filter and the side panel.

Only images seen after it was turned on count: switching it on doesn't reach back. An enhancement's result is
never enhanced again.
"""
from __future__ import annotations

import logging
import math
import time

from . import comfy, db, enhance, generate, jobqueue, prefs, queue, scores, users
from .generate import GenError
from .states import IMG

log = logging.getLogger("comfyshelf.auto")

SINCE, ACTIVE = "auto:since", "auto:active"
TICK = 10  # seconds between looks
SETTLE = 300  # a batch whose jobs are done may still have images to scan: wait this long for them


def _switched(mode: str) -> None:
    """Turned on (or to a dry run) from off: from now on."""
    c = db.connect()
    if mode and db.get_setting(c, ACTIVE) != "1":
        db.set_setting(c, SINCE, time.time())
    db.set_setting(c, ACTIVE, "1" if mode else "0")
    c.commit()


prefs.on("auto.when.mode", _switched)


def steps() -> list[str]:
    return [st for st in enhance.ORDER if getattr(prefs.now().auto.steps, st)]


# ---------------------------------------------------------------- judging one image
def _stars(mine: int | None, aesthetic: float | None) -> int:
    if mine:
        return mine
    return 0 if aesthetic is None else 1 + sum(aesthetic >= cut for cut in prefs.now().gallery.scores.star_cuts)


def judge(r) -> tuple[str, str | None, str | None]:
    """(state, reason, what failed) on quality alone: passed, failed or waiting (for its score).
    r: mine (your stars), scored (it has scores), aesthetic, match."""
    q = prefs.now().auto.quality
    stars, aes, match = q.min_stars, q.min_aesthetic, q.min_match
    ranked = q.best_n or q.best_pct
    if not r["scored"] and (aes or match or ranked or (stars and not r["mine"])):
        return "waiting", "waiting for its score" if prefs.now().gallery.scores.on else "automatic scores are off", None
    got = _stars(r["mine"], r["aesthetic"])
    if stars and got < stars:
        return "failed", f"{got} stars, minimum is {stars}", "stars"
    if aes and (r["aesthetic"] is None or r["aesthetic"] < aes):
        return "failed", f"aesthetic {r['aesthetic'] or 0:.2f}, minimum is {aes:g}", "aesthetic"
    if match and (r["match"] is None or r["match"] < match):
        return "failed", f"match {r['match'] or 0:.1f} < {match:g}", "match"
    return "passed", None, None


# what's known of each image: its score, your stars, the job that made it
_ROW = f"""SELECT i.id, i.made_at, s.aesthetic, s.match, s.sha256 IS NOT NULL AS scored, r.value AS mine, sub.kind, sub.batch
           FROM images i
           LEFT JOIN scores s ON s.sha256 = i.sha256 AND s.model = '{scores.MODEL}'
           LEFT JOIN attribute_values r ON r.profile = i.profile AND r.attr = 'stars' AND r.kind = 'image' AND r.target = i.sha256
           LEFT JOIN submissions sub ON sub.id = (SELECT id FROM submissions WHERE gen_sig = i.gen_sig AND profile = i.profile ORDER BY id DESC LIMIT 1)"""


def _set(c, iid: int, state: str, reason: str | None = None, prompt_id: str | None = None) -> None:
    c.execute("""INSERT INTO auto(image_id, state, reason, prompt_id, at) VALUES (?,?,?,?,?)
                 ON CONFLICT(image_id) DO UPDATE SET state=excluded.state, reason=excluded.reason,
                 prompt_id=coalesce(excluded.prompt_id, auto.prompt_id), at=excluded.at""", (iid, state, reason, prompt_id, time.time()))


def _rank(c, batch: str, open_ids: set[int]) -> dict[int, tuple[str, str | None]]:
    """The batch's undecided images: passed (among the best), failed, or waiting (the batch isn't done)."""
    wait = lambda why: {i: ("waiting", why) for i in open_ids}
    subs = c.execute("SELECT status, gen_sig FROM submissions WHERE batch=?", (batch,)).fetchall()
    if any(s["status"] == "queued" for s in subs):
        return wait("waiting for its batch")
    rows = c.execute(_ROW + f" WHERE i.missing = {IMG.PRESENT} AND EXISTS (SELECT 1 FROM submissions b WHERE b.batch = ? AND b.gen_sig = i.gen_sig AND b.profile = i.profile)", (batch,)).fetchall()
    done = sum(s["status"] == "done" for s in subs)
    if len(rows) < done and time.time() - max((r["made_at"] or 0) for r in rows) < SETTLE:
        return wait("waiting for the rest of its batch")
    judged = {r["id"]: judge(r) for r in rows}
    if any(j[0] == "waiting" for j in judged.values()):
        return wait("waiting for its batch's scores")
    n, pct = prefs.now().auto.quality.best_n, prefs.now().auto.quality.best_pct
    keep = min(n or len(rows), math.ceil(len(rows) * pct / 100) if pct else len(rows))
    good = sorted((r for r in rows if judged[r["id"]][0] == "passed"), key=lambda r: (r["mine"] or 0, r["aesthetic"] or 0), reverse=True)
    best = {r["id"] for r in good[:keep]}
    why = f"not in the best {n} of its batch" if n and keep == n else f"not in the top {pct}% of its batch"
    return {i: judged[i][:2] if judged[i][0] != "passed" else ("passed", None) if i in best else ("failed", why) for i in open_ids if i in judged}


def decide(c) -> list[int]:
    """Judge the undecided new images; returns those that passed (not yet queued)."""
    since = float(db.get_setting(c, SINCE) or time.time())
    rows = c.execute(_ROW + f""" LEFT JOIN auto a ON a.image_id = i.id
                     WHERE i.missing = {IMG.PRESENT} AND i.has_meta=1 AND i.graph_json IS NOT NULL AND i.made_at >= ?
                       AND (a.state IS NULL OR a.state = 'waiting')""", (since,)).fetchall()
    a = prefs.now().auto
    source, ranked = a.when.source, bool(a.quality.best_n or a.quality.best_pct)
    passed, batches = [], {}
    for r in rows:
        if r["kind"] in ("enhance", "auto"):
            _set(c, r["id"], "skipped", "already an enhanced image")
        elif source == "tasks" and r["kind"] != "task":
            _set(c, r["id"], "skipped", "not from New task")
        elif ranked and r["batch"] and r["kind"] == "task":
            batches.setdefault(r["batch"], set()).add(r["id"])
        else:
            state, reason, _ = judge(r)
            _set(c, r["id"], state, reason)
            if state == "passed":
                passed.append(r["id"])
    for batch, ids in batches.items():
        for iid, (state, reason) in _rank(c, batch, ids).items():
            _set(c, iid, state, reason)
            if state == "passed":
                passed.append(iid)
    c.commit()
    return passed


# ---------------------------------------------------------------- queueing
def send(c, ids: list[int], client: comfy.Client, by_hand: bool = False) -> dict:
    """Queue the enhancement of these images with this page's settings; each one's state follows."""
    order = steps()
    if not order:
        for iid in ids:
            _set(c, iid, "passed", "no steps on")
        c.commit()
        return {"sent": 0}
    out = {"sent": 0}
    chunks: list[tuple[int | None, list[int]]] = []
    if by_hand:  # asked for in a request: in that request's space
        chunks = [(None, ids[i:i + generate.MAX_JOBS]) for i in range(0, len(ids), generate.MAX_JOBS)]
    else:  # on its own: each image enhanced in the space it is in
        spaces: dict[int, list[int]] = {}
        for i in range(0, len(ids), 900):
            part = ids[i:i + 900]
            for r in c.execute(f"SELECT id, profile FROM images WHERE id IN ({','.join('?' * len(part))})", part):
                spaces.setdefault(r["profile"], []).append(r["id"])
        chunks = [(p, of[i:i + generate.MAX_JOBS]) for p, of in spaces.items() for i in range(0, len(of), generate.MAX_JOBS)]
    for space, chunk in chunks:
        try:
            if space is None:
                r = enhance.submit(c, chunk, order, {"front": prefs.now().auto.steps.front}, client, which="auto")
            else:
                with users.acting(c, space):
                    r = enhance.submit(c, chunk, order, {"front": prefs.now().auto.steps.front}, client, which="auto")
        except (GenError, comfy.ComfyError, PermissionError) as e:  # ComfyUI lacks a node or is away, or the space is at its limit: try again later
            for iid in chunk:
                _set(c, iid, "waiting" if not by_hand else "error", str(e))
            c.commit()
            if by_hand:
                raise
            continue
        for it in r["items"]:
            if it["status"] == "sent":
                _set(c, it["id"], "queued", "by hand" if by_hand else None, it["prompt_id"])
            elif it["status"] in ("exists", "queued"):
                _set(c, it["id"], "queued", it["reason"])
            elif it["status"] == "failed":
                _set(c, it["id"], "error", it["reason"])
            else:
                _set(c, it["id"], "waiting", it["reason"])
        out["sent"] += r["sent"]
        c.commit()
    return out


def tick(c, client: comfy.Client) -> None:
    mode = prefs.now().auto.when.mode
    if not mode:
        return
    try:
        generate.refresh(c, client)  # which jobs are done (batches wait for theirs)
    except comfy.ComfyError:
        pass
    passed = decide(c)
    if passed and mode == "on":
        send(c, passed, client)


def rated(c, ids: list[int], stars: int, client: comfy.Client) -> None:
    """Your stars, given below the minimum, take back an enhancement still waiting in the queue."""
    need = prefs.now().auto.quality.min_stars
    if not (stars and need and stars < need and ids):
        return
    rows = c.execute(f"SELECT image_id, prompt_id FROM auto WHERE state='queued' AND prompt_id IS NOT NULL AND image_id IN ({','.join('?' * len(ids))})",
                     ids).fetchall()
    if not rows:
        return
    waiting = set(jobqueue.waiting_ids(c))
    take = [r for r in rows if r["prompt_id"] in waiting]
    if take:
        queue.cancel(c, client, [r["prompt_id"] for r in take])
    for r in take:
        _set(c, r["image_id"], "failed", f"{stars} stars, minimum is {need}")
    c.commit()


def preview(c, last: int = 200) -> dict:
    """With the minimums now set, how many of the last images would pass on quality (batches aside):
    {of, passed, failed: {stars, aesthetic, match}, unscored}."""
    rows = c.execute(_ROW + f" WHERE i.profile = ? AND i.missing = {IMG.PRESENT} AND i.has_meta=1 AND coalesce(sub.kind, '') NOT IN ('enhance', 'auto') ORDER BY i.made_at DESC LIMIT ?",
                     (users.profile_id(), last)).fetchall()  # the request's space: no count of another's
    out = {"of": len(rows), "passed": 0, "failed": {"stars": 0, "aesthetic": 0, "match": 0}, "unscored": 0}
    for r in rows:
        state, _, what = judge(r)
        if state == "passed":
            out["passed"] += 1
        elif state == "waiting":
            out["unscored"] += 1
        else:
            out["failed"][what] += 1
    return out


def worker(client_of):
    """Look every few seconds while the server runs (client_of: the ComfyUI client now, as its address may change)."""
    from .workers import Loop
    return Loop("auto-enhance", TICK, lambda: tick(db.connect(), client_of()))
