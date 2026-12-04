"""The API's description (OpenAPI), from the routes and app/schemas.py: python -m app.openapi FILE.
The frontend's types are generated from it (web: npm run api); tests/test_contract.py checks it's current."""
from __future__ import annotations

import json
import os
import sys
import tempfile


def spec() -> dict:
    os.environ["COMFYSHELF_STRICT_API"] = "1"  # every key declared: exact types
    tmp = tempfile.mkdtemp()
    os.environ.setdefault("APP_DATA_DIR", tmp)
    os.environ.setdefault("SCAN_DIRS", tmp)
    from .web import app
    return app.openapi()


def text() -> str:
    return json.dumps(spec(), indent=1, sort_keys=True) + "\n"


if __name__ == "__main__":
    out = text()
    if len(sys.argv) > 1:
        with open(sys.argv[1], "w") as f:
            f.write(out)
    else:
        sys.stdout.write(out)
