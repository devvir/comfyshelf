"""./shelf on the computer through its helper (agent/agent.py), for Docker Desktop: `python to_host.py [KEY=VALUE...]
-- ARGS...` runs ./shelf ARGS there (with those settings), prints what it says and ends as it ended, as the command
builder.on_host gives on Linux does."""
from __future__ import annotations

import json
import os
import sys
import urllib.request

EXIT = "\x00exit "


def main(argv: list[str]) -> int:
    cut = argv.index("--") if "--" in argv else -1
    env = dict(a.split("=", 1) for a in argv[:cut] if "=" in a) if cut >= 0 else {}
    args = argv[cut + 1:]
    req = urllib.request.Request(os.environ["AGENT_URL"].rstrip("/") + "/shelf", method="POST",
                                 data=json.dumps({"args": args, "env": env}).encode(),
                                 headers={"content-type": "application/json", "x-shelf-token": os.environ.get("SHELF_TOKEN", "")})
    code = 1
    try:
        with urllib.request.urlopen(req, timeout=3600) as r:
            for raw in r:
                line = raw.decode(errors="replace")
                if line.startswith(EXIT):
                    code = int(line[len(EXIT):].strip() or 1)
                    continue
                sys.stdout.write(line)
                sys.stdout.flush()
    except OSError as e:
        print(f"ComfyShelf's helper on this computer did not answer ({e}). Run ./shelf there to start it.", file=sys.stderr)
        return 1
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
