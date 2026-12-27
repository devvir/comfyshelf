import atexit
import os
import shutil
import tempfile
import time
from pathlib import Path

# Every test run gets its own folders, set before any test imports the app (which reads its settings at import).
# No run, whole or partial, can touch the real /data.
TMP = Path(tempfile.mkdtemp(prefix="shelf-tests-"))
atexit.register(shutil.rmtree, TMP, ignore_errors=True)
os.environ.update(SCAN_DIRS=str(TMP / "images"), APP_DATA_DIR=str(TMP / "data"))
os.environ.pop("DATA_DIR_IN_CONTAINER", None)
os.environ.setdefault("SHELF_HOSTS", "testserver")  # TestClient's address (app/access.known_host)
os.environ["COMFYSHELF_STRICT_API"] = "1"  # a route answering what it doesn't declare fails (app/schemas.py)

import pytest  # noqa: E402


@pytest.fixture(autouse=True)
def _settled():
    """What the app does in reaction to a test (listeners: files following a collection, what follows a rating) is
    done before the next test starts."""
    yield
    from app import db, events
    if db._path is not None:
        events.drain()


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    """Beside a failure: how busy the machine is, and what the threads left by the app and earlier tests are at. A test that
    fails once in many runs is explained by this or not at all."""
    out = yield
    report = out.get_result()
    if not report.failed:
        return
    import collections
    import sys
    at = collections.Counter()
    for f in sys._current_frames().values():
        ours = f
        while ours and "/comfyshelf/" not in ours.f_code.co_filename:
            ours = ours.f_back
        if ours:
            at[f"{ours.f_code.co_filename.rsplit('/comfyshelf/', 1)[-1]}:{ours.f_lineno} {ours.f_code.co_name}"] += 1
    report.sections.append(("The machine", f"load {os.getloadavg()}, {os.cpu_count()} processors, {time.process_time():.0f} s of processor used by these tests\n" + "\n".join(f"{n} at {w}" for w, n in at.most_common(12))))
