"""Jobs asked for through the API, waited for: a request for several files is stored and answered at once, and its jobs
are added after it (app/orders)."""
import time


def ask(c, path: str, body: dict, within: float = 30.0) -> dict:
    """The answer, and once every job is in the queue, how it ended: sent, skipped, failed, reasons, prompt_ids (in
    the queue's order)."""
    from app import db, events
    con, ended = db.connect(), []
    last = con.execute("SELECT coalesce(MAX(rowid), 0) FROM queue").fetchone()[0]

    def heard(e):
        ended.append(e.data)
    events.on("order.done")(heard)
    try:
        r = c.post(path, json=body)
        assert r.status_code == 200, r.json()
        r = r.json()
        if not r["adding"]:
            return r
        until = time.time() + within
        while not ended:
            assert time.time() < until, "the jobs asked for were not all added in time"
            time.sleep(0.02)
    finally:
        events._listeners["order.done"].remove(heard)
    ids = [x[0] for x in con.execute("SELECT id FROM queue WHERE rowid > ? ORDER BY position", (last,))]
    return {**r, **{k: ended[0][k] for k in ("sent", "skipped", "failed", "reasons")}, "prompt_ids": ids}
