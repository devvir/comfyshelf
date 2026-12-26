"""A job that failed for want of memory, tried again with a better chance than it had (app/care.py)."""
import time

from app import care, dispatch, engines, failed, forecast, jobqueue
from tests.test_queue import graph, on, two, wait_done  # noqa: F401

SHORT = "Allocation on device failed: out of memory"
GB = 2 ** 30


def card(free: int) -> dict:
    """A card's engine holding nothing, on a card of 32 GB."""
    return {"card": {"kind": "xpu", "total": 32 * GB, "free": free * GB, "peak": None, "own": 0, "card_wide": True}, "loaded": []}


def row(c, pid):
    return c.execute("SELECT state, care, why, error, engine, pin FROM queue WHERE id = ?", (pid,)).fetchone()


def until(c, all_, what, timeout=10):
    end = time.time() + timeout
    while not what():
        assert time.time() < end, "it never happened"
        jobqueue.tick(c, all_)
        time.sleep(0.02)


def test_each_measure_is_tried_once_and_the_one_that_fits_the_failure_first():
    assert care.for_card(None, better=True, taken=9 * GB, hopeless=False) == care.OTHER
    assert care.for_card("other", better=True, taken=9 * GB, hopeless=False) == care.CLEAR
    assert care.for_card("other,anyway", better=True, taken=9 * GB, hopeless=False) == care.EMPTY
    assert care.for_card("other,clear,empty", better=True, taken=9 * GB, hopeless=False) is None
    assert care.for_card(None, better=False, taken=GB, hopeless=False) == care.EMPTY  # what a desktop takes is not the reason
    assert care.for_card(None, better=False, taken=0, hopeless=True) is None  # its like just failed with everything tried
    assert care.told("other,empty") == "ComfyShelf also ran this job on the card with more free memory and after emptying the engine's memory."
    assert care.told(None) is None


def test_a_job_too_big_for_the_machine_fails_after_every_measure_and_says_what_was_tried(two, monkeypatch):  # noqa: F811
    c, fcs, all_ = two
    monkeypatch.setattr(jobqueue, "_memory", lambda policy_margin=0.0: None)
    for fc, free in zip(fcs, (30, 31)):
        fc.fails, fc.run_seconds, fc.state = SHORT, 0.05, card(free=free)
    job = jobqueue.add(c, graph(1))
    jobqueue.set_paused(c, False)
    wait_done(c, all_, 1)
    r = row(c, job)
    assert r["state"] == "failed" and r["care"] == "other,empty"
    first, *rest = r["error"].split("\n")
    assert first == SHORT and "after emptying the engine's memory" in rest[-1]  # listed with the jobs that failed the same way
    assert failed.again(c, [job]) == 1 and row(c, job)["care"] is None  # queued by its user: it starts over
    jobqueue.stop(c, all_)


def test_a_card_another_program_uses_is_waited_for_and_can_be_used_anyway(two, monkeypatch):  # noqa: F811
    c, fcs, all_ = two
    monkeypatch.setattr(jobqueue, "_memory", lambda policy_margin=0.0: None)
    for fc in fcs:
        fc.fails, fc.run_seconds, fc.state = SHORT, 0.05, card(free=20)  # 12 of 32 GB taken, none of it an engine's
    job, other = jobqueue.add(c, graph(1)), jobqueue.add(c, graph(2))
    jobqueue.set_paused(c, False)
    until(c, all_, lambda: row(c, job)["why"] and row(c, other)["why"])
    r = row(c, job)
    assert r["state"] == "waiting" and "Another program uses" in r["why"] and r["care"] == "clear"
    before = [len(fc.received) for fc in fcs]
    for _ in range(5):
        jobqueue.tick(c, all_)
    assert [len(fc.received) for fc in fcs] == before  # waited for, not tried in a loop
    for fc in fcs:
        fc.fails = ""
    assert jobqueue.send_anyway(c, [job]) == 1
    until(c, all_, lambda: row(c, job)["state"] == "done")
    assert row(c, other)["state"] == "waiting"
    fcs[1].state = card(free=31)  # the program was closed on one card
    all_.all[1].client._state = None
    until(c, all_, lambda: row(c, other)["state"] == "done")
    assert on(c, other) == "gpu1"


def test_the_side_engines_of_a_card_are_not_another_program():
    e = lambda i, **k: engines.Engine(i, None, free=20 * GB, total=32 * GB, card_wide=True, **k)  # noqa: E731
    main, side = e("gpu0", own=GB), e("side-1-1", own=9 * GB)
    assert engines.taken(main, engines.Engines([main])) > 10 * GB
    assert engines.taken(main, engines.Engines([main], side=[side])) < 2 * GB


def test_a_job_that_must_run_alone_waits_for_the_others_and_nothing_starts_beside_it():
    J, C = dispatch.Job, dispatch.Card
    alone, small = J("a", alone=True), J("b")
    working, resting = {"gpu1": C(busy=True)}, {"gpu1": C()}
    assert dispatch.pick([alone, small], "gpu0", others=working) is None  # nothing before it either, or its turn never comes
    assert dispatch.pick([alone, small], "gpu0", others=resting).job == alone
    assert dispatch.pick([small], "gpu0", others={"gpu1": C(busy=True, alone=True)}) is None
    assert dispatch.pick([small, alone], "gpu0", others=working).job == small  # not first yet
    hurry = J("h", urgent=True)
    assert dispatch.pick([alone, hurry], "gpu0", others=working).job == hurry


def test_a_job_whose_engine_died_beside_another_job_runs_alone_the_next_time(two, monkeypatch):  # noqa: F811
    c, fcs, all_ = two
    monkeypatch.setattr(jobqueue, "_memory", lambda policy_margin=0.0: None)
    for fc in fcs:
        fc.run_seconds = 30
    a, b, d = (jobqueue.add(c, graph(i)) for i in range(3))
    jobqueue.set_paused(c, False)
    jobqueue.tick(c, all_)
    until(c, all_, lambda: fcs[1].running is not None)
    fcs[1].restart()  # it knows nothing of the job
    until(c, all_, lambda: row(c, b)["care"] == "alone")
    jobqueue.tick(c, all_)
    assert row(c, b)["state"] == "waiting" and row(c, b)["why"] == care.ALONE_TEXT and row(c, d)["state"] == "waiting"
    jobqueue.cancel(c, all_, [a])
    until(c, all_, lambda: row(c, b)["state"] == "running")
    for _ in range(3):
        jobqueue.tick(c, all_)
    assert row(c, d)["state"] == "waiting" and row(c, b)["why"] == "Runs on its own"
    jobqueue.stop(c, all_)


def test_a_job_that_runs_alone_on_one_card_is_not_overtaken_by_the_other(two, monkeypatch):  # noqa: F811
    """Kept for one card, it is not among the jobs the other may take: that one starts nothing before it all the same."""
    c, fcs, all_ = two
    monkeypatch.setattr(jobqueue, "_memory", lambda policy_margin=0.0: None)
    for fc in fcs:
        fc.run_seconds = 30
    first = jobqueue.add(c, graph(0))
    jobqueue.set_paused(c, False)
    until(c, all_, lambda: row(c, first)["state"] == "running")
    ran = row(c, first)["engine"]
    other = next(e.id for e in all_ if e.id != ran)
    jobqueue.set_paused(c, True)
    alone, behind = jobqueue.add(c, graph(1)), [jobqueue.add(c, graph(i)) for i in (2, 3)]
    c.execute("UPDATE queue SET care = 'alone', pin = ? WHERE id = ?", (ran, alone))
    c.commit()
    jobqueue.set_paused(c, False)
    for _ in range(10):  # the other card is free all along
        jobqueue.tick(c, all_)
    assert [row(c, j)["state"] for j in behind] == ["waiting"] * 2 and other != ran
    until(c, all_, lambda: any(fc.running and fc.running[0] == first for fc in fcs))
    jobqueue.cancel(c, all_, [first])
    until(c, all_, lambda: row(c, alone)["state"] == "running")
    assert row(c, alone)["engine"] == ran and [row(c, j)["state"] for j in behind] == ["waiting"] * 2
    until(c, all_, lambda: any(fc.running and fc.running[0] == alone for fc in fcs))  # started, not only handed over: an interrupt is for the job at work
    jobqueue.cancel(c, all_, [alone])
    until(c, all_, lambda: all(row(c, j)["state"] == "running" for j in behind))  # then the rest, on both
    jobqueue.stop(c, all_)


def test_the_queueing_window_says_when_a_job_asks_a_lot_of_the_machine():
    say = forecast.said
    assert say(20 * GB, 20 * GB, [32 * GB], 64 * GB) is None
    assert say(38 * GB, 20 * GB, [32 * GB, 24 * GB], 64 * GB) == "This job needs about 38 GB of card memory, and the largest card has 32 GB. It may run slowly or fail."
    assert say(20 * GB, 80 * GB, [32 * GB], 64 * GB).startswith("This job needs about 80 GB of RAM, and the machine has 64 GB.")
    assert say(20 * GB, 40 * GB, [32 * GB, 32 * GB], 64 * GB).endswith("There is room for one such job at a time, so two cards do not run it together.")
    assert say(20 * GB, 40 * GB, [32 * GB], 64 * GB) is None  # one card: never two at a time
    assert say(None, None, [], None) is None and say(90 * GB, None, [], 64 * GB) is None  # nothing known of the cards (or none): nothing said


def test_the_forecast_reads_what_the_models_were_seen_to_take(two, monkeypatch):  # noqa: F811
    c, _, all_ = two
    monkeypatch.setattr(engines, "machine", all_)
    monkeypatch.setattr(jobqueue, "_memory", lambda policy_margin=0.0: dispatch.Memory(free=60 * GB, total=64 * GB))
    for e in all_:
        e.total = 32 * GB
    g = graph(1)
    assert forecast.of(c, g, None) is None  # files not found, never run
    c.execute("INSERT INTO needs (models, peak, at, ram) VALUES (?, ?, 0, ?)", (jobqueue._key(dispatch.models_of(g)), 21 * GB, 41 * GB))
    assert forecast.of(c, g, None) == {"text": "This job needs about 41 GB of RAM, and the machine has 64 GB. There is room for one such job at a time, so two cards do not run it together.", "use": {}, "short": False}
