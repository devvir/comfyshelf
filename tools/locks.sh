#!/usr/bin/env bash
# Writes the versions of every Python package ComfyShelf is built with, so an install is the same whenever and
# wherever it is made. Nothing is installed; pip only works out the versions.
#   engine/locks/<hardware>.txt   the engine: PyTorch for that hardware, then everything ComfyUI (at the release in
#                                 engine/comfyui.txt) and the built-in node packs (engine/custom_nodes.txt) need
#   engine/locks/preinstalled.txt the same without PyTorch, for a base image that brings its own (AMD)
#   requirements.lock             the API: requirements.txt and everything it needs
# Run it with Python 3.12 on Linux x86-64, as the "Engine versions" workflow does: the versions are those for the
# machine it runs on.
#   tools/locks.sh [HARDWARE...]     default: cpu xpu cu128 cu132 (NVIDIA has two: ./shelf picks by driver and card)
set -euo pipefail
cd "$(dirname "$0")/.."
kinds=("$@"); [ ${#kinds[@]} -gt 0 ] || kinds=(cpu xpu cu128 cu132)
index=${TORCH_INDEX:-https://download.pytorch.org/whl}   # PyTorch's own index: a folder per kind of hardware
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT

# what the engine installs: ComfyUI's requirements at its release, and each built-in pack's at its commit
release=$(grep -v '^\s*#' engine/comfyui.txt | grep . | head -1)
raw() { curl -fsSL --retry 3 "https://raw.githubusercontent.com/$1/$2/requirements.txt"; }
raw Comfy-Org/ComfyUI "$release" > "$tmp/req-0.txt"
n=0
grep -v '^\s*#' engine/custom_nodes.txt | while read -r url commit; do
  [ -n "$url" ] || continue
  n=$((n + 1)); repo=${url#https://github.com/}; repo=${repo%.git}
  raw "$repo" "$commit" > "$tmp/req-$n.txt" 2>/dev/null || rm -f "$tmp/req-$n.txt"   # a pack without requirements
done
reqs=(); for f in "$tmp"/req-*.txt; do reqs+=(-r "$f"); done

resolve() {  # REPORT ARGS...: what pip would install, as its report
  local out=$1; shift
  pip install --quiet --dry-run --ignore-installed --prefer-binary --report "$out" "$@"
}
written() {  # REPORT [skip-pattern]: name==version lines, sorted; a package installed from an address is left out (it names its own version)
  python3 - "$@" <<'PY'
import json, re, sys
skip = re.compile(sys.argv[2]) if len(sys.argv) > 2 else None
rows = {}
for i in json.load(open(sys.argv[1]))["install"]:
    name = re.sub(r"[-_.]+", "-", i["metadata"]["name"]).lower()
    if "vcs_info" in i.get("download_info", {}) or (skip and skip.search(name)):
        continue
    rows[name] = i["metadata"]["version"]
for name in sorted(rows):
    print(f"{name}=={rows[name]}")
PY
}
TORCH='^(torch|torchvision|torchaudio)$'

for k in "${kinds[@]}"; do
  # PyTorch first, from its own index alone: the newest three that go together for this hardware
  resolve "$tmp/$k-torch.json" --only-binary :all: --index-url "$index/$k" torch torchvision torchaudio
  written "$tmp/$k-torch.json" | grep -E '^(torch|torchvision|torchaudio)==' > "$tmp/$k-torch.txt"
  # then everything else, with PyTorch held at those versions
  resolve "$tmp/$k.json" --extra-index-url "$index/$k" -c "$tmp/$k-torch.txt" "${reqs[@]}" torch torchvision torchaudio
  {
    echo "# The engine's Python packages for $k, written by tools/locks.sh"
    echo "# for ComfyUI $release"
    for name in torch torchvision torchaudio; do grep "^$name==" "$tmp/$k-torch.txt"; done
    written "$tmp/$k.json" "$TORCH"
  } > "engine/locks/$k.txt"
  echo "$k: $(grep -E '^(torch|torchvision|torchaudio)==' "engine/locks/$k.txt" | tr '\n' ' ')and $(grep -vcE '^#|^(torch|torchvision|torchaudio)==' "engine/locks/$k.txt") more"
done

# a base image with its own PyTorch (AMD): the same packages, PyTorch and what only its other builds need left out
if [ -f "$tmp/cpu.json" ]; then
  { echo "# The engine's Python packages beside a base image's own PyTorch, written by tools/locks.sh"
    echo "# for ComfyUI $release"
    written "$tmp/cpu.json" "$TORCH"; } > engine/locks/preinstalled.txt
fi

# the API (the CPU build of PyTorch, for the automatic scores). Versions without the build's mark, so the same
# file serves an ARM machine, where PyTorch's index names its builds plainly.
resolve "$tmp/api.json" --extra-index-url "$index/cpu" -r requirements.txt
{ echo "# Every Python package of the API at its version, written by tools/locks.sh from requirements.txt"
  written "$tmp/api.json" | sed 's/+cpu$//'; } > requirements.lock
echo "api: $(grep -vc '^#' requirements.lock) packages"
