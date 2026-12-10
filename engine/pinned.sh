#!/bin/sh
# pinned.sh STAGE FILE... -- COMMAND...: runs COMMAND (a step of the build that installs Python packages) so that a
# rebuild with nothing changed installs the same versions again, on this machine.
# The lock (PIP_CONSTRAINT) names every package of a plain install. A pack you added, or another ComfyUI release,
# brings packages it does not name: those are the newest at the time. What the step installed is kept (in a build
# cache, outside the image) under the FILEs' content: the lock, the release, the list of packs. The next build with
# the same FILEs holds every package at what was kept. A change to any FILE (a pack added, ComfyShelf updated) is
# the moment newer versions may come in.
set -e
stage=$1; shift
files=
while [ "$1" != -- ]; do files="$files $1"; shift; done
shift
kept=/var/cache/pinned
key=$(cat $files 2>/dev/null | sha256sum | cut -c1-24)
was="$kept/$stage-$key.txt"
if [ -d "$kept" ] && [ -f "$was" ] && [ -n "$PIP_CONSTRAINT" ]; then
  # the lock's lines first; of what was kept, only the packages the lock does not name
  python3 - "$PIP_CONSTRAINT" "$was" > /tmp/pinned.txt <<'PY'
import re, sys
name = lambda line: re.sub(r"[-_.]+", "-", re.split(r"[=<>!~ ]", line, maxsplit=1)[0]).lower()
lock = [l.strip() for l in open(sys.argv[1]) if l.strip() and not l.startswith("#")]
have = {name(l) for l in lock}
print("\n".join(lock + [l.strip() for l in open(sys.argv[2]) if "==" in l and " @ " not in l and name(l) not in have]))
PY
  export PIP_CONSTRAINT=/tmp/pinned.txt
  echo "pinned: $stage as built before"
fi
"$@"
if [ -d "$kept" ]; then pip freeze --all 2>/dev/null | grep -v ' @ \|^-e ' > "$was.new" && mv "$was.new" "$was"; fi
