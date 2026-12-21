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
# model folders 2 and 3 (MODELS2_ID, MODELS3_ID: ./shelf folder) are model folders of ComfyUI's too, mains first, so
# a model in an archive or a backup is never missing while its drive is mounted: it loads from there (more slowly),
# and ComfyShelf brings it back to a main meanwhile. MODELSn_ROOT: where the folder is (the native engine names it
# itself); else /modelsN, where compose mounts its drive. The kinds listed are app/folders.py's kinds()
extra=
paths="$TEMP_DIR/model_folders.yaml"
# ComfyUI's own kinds of model folder, and every folder the built-in one has (node packs make theirs there)
kinds=$( { printf '%s\n' checkpoints diffusion_models unet loras vae text_encoders clip clip_vision upscale_models controlnet \
             embeddings hypernetworks style_models gligen photomaker latent_upscale_models audio_encoders model_patches \
             frame_interpolation sams ultralytics vae_approx
           for d in "${MODELS:-/models}"/*/; do [ -d "$d" ] && basename "$d"; done; } | grep -E '^[A-Za-z0-9_.-]+$' | sort -u)
: > "$paths"
for role in main archive backup; do
  for n in 2 3; do
    eval "id=\${MODELS${n}_ID:-} r=\${MODELS${n}_ROLE:-main} sub=\${MODELS${n}_SUB:-} root=\${MODELS${n}_ROOT:-}"
    [ -n "$id" ] && [ "$r" = "$role" ] || continue
    root=${root:-/models$n${sub:+/$sub}}
    { echo "comfyshelf_folder_$n:"; echo "  base_path: \"$root\""
      for k in $kinds; do echo "  $k: $k"; done; } >> "$paths"
  done
done
[ -s "$paths" ] && extra="--extra-model-paths-config $paths"
exec "$PYTHON" "$COMFY_DIR/main.py" --listen "$HOST" --port "$PORT" --disable-auto-launch \
  --models-directory "$MODELS" --output-directory "$DATA/output/.staging" --input-directory "$DATA/input" \
  --user-directory "$DATA/user" --temp-directory "$TEMP_DIR" $HW_ARGS $cache $extra $COMFY_ARGS
