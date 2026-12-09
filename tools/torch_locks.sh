#!/usr/bin/env bash
# Writes engine/locks/<hardware>.txt: the newest PyTorch, torchvision and torchaudio that go together, for each
# kind of hardware the engine is built for. Nothing is installed; pip only works out the versions.
#   tools/torch_locks.sh [HARDWARE...]     default: cpu xpu cu128
set -euo pipefail
cd "$(dirname "$0")/.."
kinds=("$@"); [ ${#kinds[@]} -gt 0 ] || kinds=(cpu xpu cu128)
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
for k in "${kinds[@]}"; do
  pip install --quiet --dry-run --ignore-installed --report "$tmp/$k.json" --target "$tmp/none" \
    --only-binary :all: --python-version 3.12 --platform manylinux_2_28_x86_64 --platform linux_x86_64 \
    --index-url "https://download.pytorch.org/whl/$k" torch torchvision torchaudio
  python3 - "$tmp/$k.json" "$k" > "engine/locks/$k.txt" <<'PY'
import json, sys
found = {i["metadata"]["name"]: i["metadata"]["version"] for i in json.load(open(sys.argv[1]))["install"]}
print(f"# PyTorch for {sys.argv[2]}, written by tools/torch_locks.sh")
for name in ("torch", "torchvision", "torchaudio"):
    print(f"{name}=={found[name]}")
PY
  echo "$k: $(grep -v '^#' "engine/locks/$k.txt" | tr '\n' ' ')"
done
