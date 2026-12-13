"""Stress tests: the app at the size of a library that has been used for a year. Run by hand, from time to time
(tools/stress), never by the normal test run or by CI: they take minutes, and what they measure depends on the machine.

Each test does one large thing through the API, the way the page does, and times it against a budget in seconds
(timed). Everything runs on one library, made once: STRESS_IMAGES images (5,000 unless set) scanned from files, a
stand-in engine, and the queue's worker ticking as it does in the real app. At the end the times are listed, slowest
against its budget first, and the run fails if any went over.

A file here is one area (stress_<area>.py) and is found by its name: a new area is a new file.

    STRESS_IMAGES   images in the library (5000)
    STRESS_JOBS     jobs in a New task batch (1000, the most a batch takes)
    STRESS_SLOW     every budget times this (1): 2 or 3 on a slow or busy machine"""
from __future__ import annotations

import os
import random
import time
from contextlib import contextmanager

import pytest

IMAGES = int(os.environ.get("STRESS_IMAGES", 5000))
JOBS = int(os.environ.get("STRESS_JOBS", 1000))
SLOW = float(os.environ.get("STRESS_SLOW", 1))
TIMES: list[tuple[str, float, float]] = []  # what was done, how long it took, its budget


@contextmanager
def timed(what: str, budget: float):
    """Times what happens inside against a budget (seconds, for the default sizes on an ordinary laptop). Over budget
    is told at the end with every other time, not here: one slow thing does not hide the next."""
    began = time.perf_counter()
    yield
    TIMES.append((what, time.perf_counter() - began, budget * SLOW))


def ok(r):
    """An answer that went well, read."""
    assert r.status_code == 200, (r.request.method, str(r.request.url)[:120], r.status_code, r.text[:300])
    return r.json()


WORDS = ("portrait photo woman man city street cafe window light rain evening golden hour forest path mountain lake boat harbor market "
         "old town alley neon sign umbrella coat scarf red blue green jacket hat glasses smiling looking away walking sitting standing "
         "35mm film grain shallow depth of field bokeh overcast soft shadows backlit rim light detailed skin natural colors").split()
CHECKPOINTS = ("juggernautXL_ragnarok.safetensors", "cyberrealisticXL_v60.safetensors")  # the two the stand-in engine has


def _prompts(rnd: random.Random, n: int) -> list[str]:
    """Prompts of about a hundred words. One in ten is another with a character or two changed (a dot, a comma)."""
    out: list[str] = []
    for i in range(n):
        if out and i % 10 == 9:
            base = rnd.choice(out)
            at = rnd.randrange(len(base))
            out.append(base[:at] + rnd.choice(".,;") + base[at:])
        else:
            out.append(", ".join(" ".join(rnd.choice(WORDS) for _ in range(rnd.randint(2, 5))) for _ in range(28)) + f", take {i}")
    return out


def _write(folder, n: int) -> None:
    """n small PNGs with the workflow ComfyUI would have saved: sweeps of seed, CFG and steps over the prompts, in
    folders of a few hundred."""
    from tests.samples import graph, write_png
    rnd = random.Random(11)
    prompts = _prompts(rnd, max(20, n // 12))
    for i in range(n):
        scene = prompts[(i // 12) % len(prompts)]  # a dozen images a prompt
        g = graph(ckpt=CHECKPOINTS[(i // 144) % 2], cfg=(1.0, 1.2, 1.4, 1.6, 1.8, 2.0)[i % 6], steps=(6, 8)[(i // 6) % 2], seed=1000 + i // 4, scene=scene,
                  loras=() if i % 7 == 0 else ("dmd2_sdxl_4step_lora_fp16.safetensors",))
        write_png(folder / f"batch{i // 400:03d}" / f"ComfyUI_{i:06d}_.png", g, (40 + i % 200, 90, 120), str(i))


class Library:
    """The app with the large library in it: its API (get, post, put), and what the tests share."""

    def __init__(self, client, engine):
        self.client, self.engine = client, engine
        self.get = lambda url, **params: ok(client.get(url, params=params))
        self.post = lambda url, body=None: ok(client.post(url, json=body or {}))
        self.put = lambda url, body=None: ok(client.put(url, json=body or {}))

    def ids(self, n: int, **filters) -> list[int]:
        """The first n images of the gallery as it is filtered."""
        return self.get("/api/images/ids", **{"meta": "with", **filters})["ids"][:n]

    def wait(self, limit: float = 900) -> None:
        """Until the background work started (a scan, files moving) is done."""
        end = time.time() + limit
        while time.time() < end:
            if not self.get("/api/jobs")["running"]:
                return
            time.sleep(0.2)
        raise AssertionError("background work did not finish")

    def settled(self, limit: float = 600) -> None:
        """Until what follows a change is done too (files following a collection, counts): part of what it costs."""
        from app import events
        events.drain(limit)


@pytest.fixture(scope="session")
def lib():
    from fastapi.testclient import TestClient
    from tests import conftest as base
    from tests.fake_comfy import FakeComfy
    from app import comfy, context
    import app.web as web
    folder = base.TMP / "images"
    began = time.perf_counter()
    _write(folder, IMAGES)
    print(f"\n{IMAGES} images written in {time.perf_counter() - began:.0f} s (not timed against anything)")
    engine = FakeComfy(folder / ".staging")
    engine.paused = True  # jobs wait: a queue of a thousand is what is measured, not the engine
    srv = engine.serve()
    context.comfy_client = comfy.Client(f"http://127.0.0.1:{srv.server_address[1]}")
    with TestClient(web.app) as client:
        library = Library(client, engine)
        with timed(f"scan {IMAGES} new images (recorded; their thumbnails come after)", 0.008 * IMAGES):
            library.post("/api/jobs/scan")
            library.wait()
        assert library.get("/api/facets")["counts"]["total"] >= IMAGES
        yield library
    srv.shutdown()


def pytest_terminal_summary(terminalreporter):
    if not TIMES:
        return
    w = terminalreporter.write_line
    w("")
    w(f"Stress: {IMAGES} images, batches of {JOBS} jobs" + (f", budgets x{SLOW:g}" if SLOW != 1 else ""))
    w(f"{'seconds':>9} {'budget':>8}   what")
    for what, took, budget in sorted(TIMES, key=lambda t: t[2] / max(t[1], 1e-9)):
        w(f"{took:9.2f} {budget:8.1f}   {what}" + ("   OVER" if took > budget else ""))


def pytest_sessionfinish(session):
    over = [t for t in TIMES if t[1] > t[2]]
    if over and session.exitstatus == 0:
        session.exitstatus = 1
