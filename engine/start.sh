#!/bin/sh
# ComfyUI with its folders where the stack keeps them (docker-compose.yml). The same on macOS, where the engine runs
# as a program (engine/native.sh): COMFY_DIR, PYTHON and TEMP_DIR say where its ComfyUI, Python and scratch are.
set -e
COMFY_DIR=${COMFY_DIR:-/opt/comfyui} PYTHON=${PYTHON:-python} TEMP_DIR=${TEMP_DIR:-/tmp/comfy}
# new images go to output/.staging: ComfyShelf watches that one folder and files them into their space's images/<collection>/
mkdir -p "$DATA/output/.staging" "$DATA/input" "$DATA/user" "$TEMP_DIR"
# Windows (WSL2): the GPU's libraries come from WSL itself (/usr/lib/wsl, given to the container by ./shelf)
if [ -d /usr/lib/wsl/lib ]; then export LD_LIBRARY_PATH="/usr/lib/wsl/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"; fi
# what the engine keeps of a job for the next one (ENGINE_CACHE in .env). auto: on the CPU, the last job's results
# (--cache-classic). Models live in RAM there, and ComfyUI's own default (a cache that gives up results when RAM runs
# short) can drop a model a job is using and load it again beside the old copy: twice the RAM, then swapping. On a
# GPU, ComfyUI's default. A --cache-... option in COMFY_ARGS wins.
case ${ENGINE_CACHE:-auto} in
  auto) case " $HW_ARGS " in *" --cpu "*) cache=--cache-classic ;; *) cache= ;; esac ;;
  classic) cache=--cache-classic ;;
  ram) cache= ;;
  none) cache=--cache-none ;;
  lru:*) cache="--cache-lru ${ENGINE_CACHE#lru:}" ;;
  *) echo "ENGINE_CACHE=$ENGINE_CACHE is not one of auto, classic, ram, lru:N or none. The engine uses auto." >&2
     case " $HW_ARGS " in *" --cpu "*) cache=--cache-classic ;; *) cache= ;; esac ;;
esac
case " $COMFY_ARGS " in *" --cache-"*|*" --high-ram "*) cache= ;; esac
exec "$PYTHON" "$COMFY_DIR/main.py" --listen "$HOST" --port "$PORT" --disable-auto-launch \
  --models-directory "$MODELS" --output-directory "$DATA/output/.staging" --input-directory "$DATA/input" \
  --user-directory "$DATA/user" --temp-directory "$TEMP_DIR" $HW_ARGS $cache $COMFY_ARGS
