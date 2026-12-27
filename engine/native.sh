#!/bin/sh
# The engine as a program on this Mac (Apple silicon), not in a container: Docker on macOS cannot reach Apple's GPU,
# and PyTorch reaches it here (Metal, "mps"). What the engine's Dockerfile does, done here, the same way:
#   engine/native.sh build     ComfyUI at the release in .shelf/engine/comfyui.txt, with its node packs
#                              (.shelf/engine/packs.txt and custom_nodes/), every package at the version in
#                              engine/locks/mps.txt; in .shelf/native, made again from nothing each time
#   engine/native.sh start     run it in the background (its log: .shelf/native/engine.log)
#   engine/native.sh stop | restart | status | built (whether a build is there)
# Run by ./shelf (from the ComfyShelf folder) and, for the page's Manager, by the helper (agent/agent.py).
# What it needs is fetched at fixed versions: uv (the tool that installs Python and the packages, checked against its
# hash), Python, ComfyUI, the packages. Only the Mac's own python3 (with the developer tools) and git are used as found.
set -e
cd "$(dirname "$0")/.."
N=.shelf/native
UV_VERSION=0.14.0
UV_SHA256=facb765f1064d5831935155ff350e181a691aeb57671edac3df03e4fc19c43ee   # uv-0.14.0-py3-none-macosx_11_0_arm64.whl
PYTHON_VERSION=3.12   # the newest 3.12 this uv knows: the same on every Mac with this ComfyShelf
say() { printf '%s\n' "$*"; }
die() { say "$*" >&2; exit 1; }
port() { sed -n "s/^$1=//p" .env 2>/dev/null | tail -1; }

uv_tool() {  # uv, in a Python of its own, from PyPI at its version and hash
  [ -x "$N/tools/bin/uv" ] && "$N/tools/bin/uv" --version 2>/dev/null | grep -q " $UV_VERSION" && return 0
  rm -rf "$N/tools"
  python3 -m venv "$N/tools" || die "python3 could not make a Python environment. Run: xcode-select --install"
  printf 'uv==%s --hash=sha256:%s\n' "$UV_VERSION" "$UV_SHA256" > "$N/uv.txt"
  "$N/tools/bin/pip" install --quiet --require-hashes --only-binary :all: -r "$N/uv.txt" || die "uv could not be installed."
}

release() { grep -v '^\s*#' .shelf/engine/comfyui.txt | grep . | head -1; }

lock() {  # the versions every install holds to (as the Dockerfile's engine.lock): the file for this release, or its PyTorch lines
  r=$(release)
  if grep -qx "# for ComfyUI $r" engine/locks/mps.txt || ! grep -q '^# for ComfyUI ' engine/locks/mps.txt; then grep -v '^#' engine/locks/mps.txt
  else say "ComfyUI $r is not the release these versions were worked out for: only PyTorch is held." >&2
    grep -E '^(torch|torchvision|torchaudio)==' engine/locks/mps.txt || true; fi
}

build() {
  [ "$(uname -m)" = arm64 ] || die "The engine runs as a program on Macs with Apple silicon only."
  mkdir -p "$N"
  uv_tool
  uv="$N/tools/bin/uv"
  export UV_PYTHON_INSTALL_DIR="$PWD/$N/python" UV_CACHE_DIR="$PWD/$N/cache"
  "$uv" python install --quiet "$PYTHON_VERSION"
  # built beside the one in use (two folders, A and B; .shelf/native/engine points at the one in use), so the
  # engine keeps running meanwhile and a build that fails leaves it as it was
  now=$(readlink "$N/engine" 2>/dev/null || true); [ "$now" = engine-A ] && slot=B || slot=A
  b="$N/engine-$slot"; rm -rf "$b"; mkdir -p "$b"
  "$uv" venv --quiet --seed --python "$PYTHON_VERSION" "$b/venv"
  lock > "$b/engine.lock"
  export PIP_CONSTRAINT="$PWD/$b/engine.lock" UV_CONSTRAINT="$PWD/$b/engine.lock" VIRTUAL_ENV="$PWD/$b/venv"
  export PATH="$PWD/$b/venv/bin:$PATH"
  r=$(release)
  say "Getting ComfyUI $r..."
  mkdir -p "$b/comfyui"
  curl -fsSL --retry 3 "https://codeload.github.com/Comfy-Org/ComfyUI/tar.gz/$r" | tar -xzf - -C "$b/comfyui" --strip-components 1 ||
    die "ComfyUI $r could not be downloaded."
  say "Installing PyTorch and ComfyUI's packages..."
  "$uv" pip install --quiet torch torchvision torchaudio -r "$b/comfyui/requirements.txt"
  say "Installing the node packs..."
  sh engine/install_nodes.sh .shelf/engine/packs.txt "$b/comfyui/custom_nodes" "$N/packs"
  for d in custom_nodes/*/; do   # your own packs, as in the Dockerfile: one the list has already is left as listed
    [ -d "$d" ] || continue; n=$(basename "$d"); t="$b/comfyui/custom_nodes/$n"
    if [ -e "$t" ]; then say "custom_nodes/$n: in the list already"; continue; fi
    cp -R "$d" "$t" && rm -rf "$t/.git"
    if [ -f "$t/requirements.txt" ] && ! pip install --quiet -r "$t/requirements.txt"; then
      say "NOT INSTALLED: custom_nodes/$n. Its requirements do not fit the versions this engine is built with."
      printf '%s\t\n' "custom_nodes/$n" >> "$b/comfyui/packs_failed.txt"; rm -rf "$t"; fi
  done
  cp -R engine/comfyshelf_live engine/comfyshelf_inspect engine/comfyshelf_artifacts engine/comfyshelf_repair engine/comfyshelf_photo engine/comfyshelf_gguf engine/comfyshelf_video "$b/comfyui/custom_nodes/"
  was=$(running && echo yes || true)
  stop_it
  rm -f "$N/engine" && ln -s "engine-$slot" "$N/engine"
  [ -z "$now" ] || rm -rf "${N:?}/$now"
  say "The engine is built."
  if [ -n "$was" ]; then start; fi
}

pid() { cat "$N/engine.pid" 2>/dev/null || true; }
running() { p=$(pid); [ -n "$p" ] && ps -p "$p" -o command= 2>/dev/null | grep -q 'main.py'; }

start() {
  [ -x "$N/engine/venv/bin/python" ] || build
  running && return 0
  : > "$N/engine.log"
  # as engine/start.sh runs it in the container, with this folder's models, and the output, input and user of
  # the data folder (DATA_FOLDER: this folder unless .env says another)
  HOST=127.0.0.1 PORT=$(p=$(port ENGINE_PORT); echo "${p:-8288}") MODELS="$PWD/models" DATA="$(d=$(port DATA_FOLDER); echo "${d:-$PWD}")" COMFY_DIR="$PWD/$N/engine/comfyui" \
    PYTHON="$PWD/$N/engine/venv/bin/python" TEMP_DIR="$PWD/$N/tmp" HW_ARGS="" \
    COMFY_ARGS=$(port COMFY_ARGS) ENGINE_CACHE=$(port ENGINE_CACHE) SHELF_TOKEN=$(port SHELF_TOKEN) \
    MODELS2_ID=$(port MODELS2_ID) MODELS2_ROLE=$(port MODELS2_ROLE) MODELS2_ROOT=$(port MODELS2_DIR) \
    MODELS3_ID=$(port MODELS3_ID) MODELS3_ROLE=$(port MODELS3_ROLE) MODELS3_ROOT=$(port MODELS3_DIR) \
    PYTORCH_ENABLE_MPS_FALLBACK=1 nohup sh engine/start.sh >> "$N/engine.log" 2>&1 &
  echo $! > "$N/engine.pid"
}

stop_it() {
  p=$(pid); running || { rm -f "$N/engine.pid"; return 0; }
  kill "$p" 2>/dev/null || true
  i=0; while running && [ $i -lt 20 ]; do sleep 0.5; i=$((i + 1)); done
  running && kill -9 "$p" 2>/dev/null || true
  rm -f "$N/engine.pid"
}

case ${1:-start} in
  build) build ;;
  start) start ;;   # (built first when there is no build yet)
  stop) stop_it ;;
  restart) stop_it; start ;;
  status) if running; then say running; else say stopped; fi ;;
  built) [ -x "$N/engine/venv/bin/python" ] ;;
  *) die "engine/native.sh build|start|stop|restart|status|built" ;;
esac
