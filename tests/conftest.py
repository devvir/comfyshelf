import atexit
import os
import shutil
import tempfile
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
