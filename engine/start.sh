#!/bin/sh
# ComfyUI with its folders where the stack keeps them (docker-compose.yml)
set -e
# new images go to output/.staging: ComfyShelf watches that one folder and files them into output/images/<collection>/
mkdir -p "$DATA/output/.staging" "$DATA/input" "$DATA/user" "$DATA/queue-manager" /tmp/comfy
exec python /opt/comfyui/main.py --listen "$HOST" --port "$PORT" --disable-auto-launch \
  --models-directory "$MODELS" --output-directory "$DATA/output/.staging" --input-directory "$DATA/input" \
  --user-directory "$DATA/user" --temp-directory /tmp/comfy $HW_ARGS $COMFY_ARGS
