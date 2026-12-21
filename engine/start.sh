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
# the model archive (ARCHIVE_ID, ./shelf archive): its folders are model folders too, so an archived model is never
# missing while the archive's drive is mounted. It loads from there, and ComfyShelf restores it meanwhile. ARCHIVE_ROOT:
# where it is (the native engine names the folder itself); else /archive, where compose mounts its drive
extra=
if [ -n "${ARCHIVE_ID:-}" ]; then
  root=${ARCHIVE_ROOT:-/archive${ARCHIVE_SUB:+/$ARCHIVE_SUB}}
  extra="$TEMP_DIR/archive_paths.yaml"
  { echo "comfyshelf_archive:"; echo "  base_path: \"$root\""
    for k in checkpoints diffusion_models unet loras vae text_encoders clip clip_vision upscale_models controlnet embeddings \
             hypernetworks style_models gligen photomaker latent_upscale_models audio_encoders model_patches frame_interpolation \
             sams ultralytics vae_approx; do echo "  $k: $k"; done; } > "$extra"
  extra="--extra-model-paths-config $extra"
fi
exec "$PYTHON" "$COMFY_DIR/main.py" --listen "$HOST" --port "$PORT" --disable-auto-launch \
  --models-directory "$MODELS" --output-directory "$DATA/output/.staging" --input-directory "$DATA/input" \
  --user-directory "$DATA/user" --temp-directory "$TEMP_DIR" $HW_ARGS $cache $extra $COMFY_ARGS
