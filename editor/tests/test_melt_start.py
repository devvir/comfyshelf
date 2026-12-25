"""melt runs that never begin (a race in MLT up to 7.30) are started again; one that fails for a reason says so."""
import os
import stat
import sys

import pytest

from reel.adapters.mlt import render
from reel.ports import Cancelled
from reel.service import _Never

SCRIPT = """#!{python}
import sys, time, pathlib
log = pathlib.Path({log!r}); n = len(log.read_text()) if log.exists() else 0; log.write_text("x" * (n + 1))
do = {runs!r}[min(n, {last})]
out = [a for a in sys.argv if a.startswith("avformat:")][0][9:]
if do == "hang":
    while True: time.sleep(0.04)
if do == "error": print("No such filter", file=sys.stderr)
if do == "crash": sys.exit(3)
if do == "work":
    print("Current Frame: 1, percentage: 50", file=sys.stderr); pathlib.Path(out).write_text("video")
"""


def melt(tmp_path, *runs):
    log, exe = tmp_path / "log", tmp_path / "melt"
    exe.write_text(SCRIPT.format(python=sys.executable, log=str(log), runs=runs, last=len(runs) - 1))
    exe.chmod(exe.stat().st_mode | stat.S_IXUSR)
    r, out = render.MeltRenderer(str(tmp_path / "work"), melt=str(exe)), str(tmp_path / "out.mp4")
    go = lambda cancel=_Never(): r._melt("<mlt/>", 0, 9, f"avformat:{out}", {}, 1, out, lambda _: None, cancel)
    return go, out, lambda: len(log.read_text())


@pytest.mark.parametrize("dud", ["nothing", pytest.param("hang", marks=pytest.mark.skipif(not os.path.isdir("/proc/self/task"), reason="needs /proc"))])
def test_a_run_that_never_begins_is_started_again(tmp_path, monkeypatch, dud):
    monkeypatch.setattr(render, "STUCK", 0.5)
    go, out, runs = melt(tmp_path, dud, dud, "work")
    go()
    assert os.path.exists(out) and runs() == 3


def test_a_notice_from_a_run_that_never_began_does_not_end_the_render(tmp_path):
    go, out, _ = melt(tmp_path, "error", "work")
    go()
    assert os.path.exists(out)


@pytest.mark.parametrize("fault, says", [("error", "No such filter"), ("crash", "without saying why")])
def test_a_run_that_fails_for_a_reason_says_it(tmp_path, fault, says):
    go, _, runs = melt(tmp_path, fault)
    with pytest.raises(RuntimeError, match=says):
        go()
    assert runs() == render.STARTS  # what a run says may be a library's notice, not why it did not begin: the last one's word counts


def test_runs_that_never_begin_end_in_an_error(tmp_path):
    go, _, runs = melt(tmp_path, "nothing")
    with pytest.raises(RuntimeError):
        go()
    assert runs() == render.STARTS


def test_a_stuck_run_can_be_cancelled(tmp_path):
    class Now:
        cancelled = True
    go, _, _ = melt(tmp_path, "hang")
    with pytest.raises(Cancelled):
        go(Now())
