"""New task for many images at once, and the queue it fills: counting what a batch would make, queueing it while
the queue's worker ticks, and then listing, moving and cancelling a thousand waiting jobs."""
from tests.stress.conftest import JOBS, timed

SOURCES = 50


def _batch(lib, seeds: str) -> dict:
    return {"image_ids": lib.ids(SOURCES), "seed_mode": "list", "seed_spec": seeds, "size": [832, 1216]}


def test_count_queue_and_work_the_queue(lib):
    per = max(1, JOBS // SOURCES)
    body = _batch(lib, f"910001-{910000 + per}")
    with timed(f"new task: counting {SOURCES} images x {per} seeds for the first time", 1.5):
        plan = lib.post("/api/gen/plan", body)
    with timed(f"new task: counting {SOURCES} images x {per} seeds again", 1):
        lib.post("/api/gen/plan", body)
    wide = _batch(lib, f"910001-{910000 + per * 5}")  # five times as many candidates: what is counted, not what is queued
    with timed(f"new task: counting {SOURCES} images x {per * 5} seeds (more than a batch takes)", 3):
        r = lib.client.post("/api/gen/plan", json=wide)
    assert r.status_code in (200, 400)  # refused for its size, or counted: either way, soon
    assert plan["send"] > JOBS * 0.8, str({k: v for k, v in plan.items() if k not in ("plans", "seeds", "exist_seeds", "edits")})[:600]
    with timed(f"new task: queueing {plan['send']} jobs", 5):
        sent = lib.post("/api/gen/submit", body)
    assert sent["sent"] == plan["send"]
    with timed("new task: counting the same batch, now queued", 1):
        again = lib.post("/api/gen/plan", body)
    assert again["send"] == 0 and again["queued"] == sent["sent"]

    # one more job, with all those waiting: adding to a queue costs the same however long the queue is
    one = {"image_id": body["image_ids"][0], "seed_mode": "list", "seed_spec": "990001", "size": [832, 1216]}
    from app import db, placeholders
    assert db.connect().execute(f"SELECT COUNT(*) FROM images WHERE missing = {placeholders.QUEUED}").fetchone()[0] <= 1  # only a running job has a row
    with timed(f"queue: the running jobs' images kept in step, {sent['sent']} waiting (at every tick)", 0.02):
        placeholders.sync(db.connect())
    with timed(f"new task: counting one job, {sent['sent']} waiting", 0.3):
        lib.post("/api/gen/plan", one)
    with timed(f"new task: queueing one job, {sent['sent']} waiting", 0.1):
        assert lib.post("/api/gen/submit", one)["sent"] == 1
    one["seed_spec"] = "990002"
    with timed(f"new task: queueing one more job, {sent['sent']} waiting", 0.1):
        assert lib.post("/api/gen/submit", one)["sent"] == 1

    with timed("queue: the first page, the first time (every new job read once)", 2):
        q = lib.get("/api/queue")
    with timed("queue: the first page, as the tab asks for it every two seconds", 0.3):
        lib.get("/api/queue")
    ids = q["ids"]
    assert len(ids) >= sent["sent"] - 1
    with timed("queue: the last page", 1):
        lib.get("/api/queue", offset=max(0, len(ids) - 100))
    with timed("queue: grouped by prompt", 1):
        lib.get("/api/queue", group="prompt")
    with timed("gallery: a page without the waiting jobs", 0.3):
        lib.get("/api/images", limit=200)
    with timed("gallery: a page with the waiting jobs shown, read for the first time", 3):
        lib.get("/api/images", limit=200, queued="1")
    with timed("gallery: a page with the waiting jobs shown, again", 1):
        lib.get("/api/images", limit=200, queued="1")
    some = ids[len(ids) // 2:][:300]
    with timed(f"queue: {len(some)} jobs moved to the top", 1):
        lib.post("/api/queue/move", {"ids": some, "to": "top"})
    with timed(f"queue: {len(some)} jobs given a collection", 2):
        lib.put("/api/attributes/collection/values", {"jobs": some, "value": "stress/queued"})
        lib.settled()
    with timed(f"queue: {len(some)} jobs cancelled", 2):
        gone = lib.post("/api/queue/cancel", {"ids": some})
    assert gone["cancelled"] >= len(some) - 1
    with timed("queue: cleared of every waiting job", 3):
        lib.post("/api/queue/clear")
    assert not lib.get("/api/queue")["ids"]
