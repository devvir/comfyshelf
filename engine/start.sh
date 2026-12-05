#!/bin/sh
# ComfyUI with its folders where the stack keeps them (docker-compose.yml)
set -e
mkdir -p "$DATA/output" "$DATA/input" "$DATA/user" "$DATA/queue-manager" /tmp/comfy
exec python /opt/comfyui/main.py --listen "$HOST" --port "$PORT" --disable-auto-launch \
  --models-directory "$MODELS" --output-directory "$DATA/output" --input-directory "$DATA/input" \
  --user-directory "$DATA/user" --temp-directory /tmp/comfy $HW_ARGS $COMFY_ARGS
