# check=skip=InvalidDefaultArgInFrom
# The engine: ComfyUI's backend at a release, with custom node packs, all built into the image. Which release
# and which packs: the config build context (DATA_DIR/engine: comfyui.txt, packs.txt; first made from this
# folder's comfyui.txt and custom_nodes.txt, then changed by the Manager, which has the image rebuilt).
# ComfyShelf is its only frontend; ComfyUI's own stays reachable on its port, for comparing.
# For the machine's GPU (./shelf finds it and sets these): BASE, an image with the GPU's runtime (Intel's,
# AMD's) or the API's own Python, and TORCH, PyTorch's build: cpu, xpu (Intel), cu132 or cu128 (NVIDIA), or "preinstalled" (the base has it).
ARG BASE
# BASE has no default on purpose: ./shelf always gives it (compose stops without it), and the API's Python is named in
# one place only. The check directive on the first line keeps Docker from warning about the empty default.
FROM ${BASE}

ARG TORCH=cpu
ENV DEBIAN_FRONTEND=noninteractive
RUN need="git libgl1 libglib2.0-0 ca-certificates"; \
    python3 -c "import venv, ensurepip" 2>/dev/null || need="$need python3 python3-venv"; \
    apt-get update && apt-get install -y --no-install-recommends $need && rm -rf /var/lib/apt/lists/*
# a venv of its own (a base's own PyTorch stays visible when it has one)
RUN python3 -m venv $([ "$TORCH" = preinstalled ] && echo --system-site-packages) /opt/venv
ENV PATH=/opt/venv/bin:$PATH
COPY --from=config comfyui.txt /opt/comfyui.txt
RUN v=$(grep -v '^\s*#' /opt/comfyui.txt | grep . | head -1) && git init -q /opt/comfyui \
 && for n in 1 2 3 4 5; do git -c http.version=HTTP/1.1 -C /opt/comfyui fetch -q --depth 1 https://github.com/Comfy-Org/ComfyUI "$v" && break; \
      [ "$n" = 5 ] && exit 1; echo "Download failed, trying again ($n of 4)"; sleep $((n * 10)); done \
 && git -C /opt/comfyui checkout -q FETCH_HEAD \
 && rm -rf /opt/comfyui/.git
WORKDIR /opt/comfyui
# Every Python package at the version named for this hardware (locks/, written by tools/locks.sh: the same on every
# machine, whenever it is built). The file is a constraint for every pip install in this image, so nothing here is
# "the newest that day", and a node pack cannot replace PyTorch or anything else with another version.
# The file was worked out for one ComfyUI release (its second line). With another release chosen in the Manager,
# only its PyTorch lines hold: that release's own requirements decide the rest.
# A base that brings its own PyTorch (AMD's): the versions it has, and preinstalled.txt for the rest.
# pinned.sh keeps what a build installed beyond the file (a pack you added, another release), on this machine: a
# rebuild with nothing changed installs the same again.
COPY locks/ /opt/locks/
COPY pinned.sh /opt/pinned.sh
RUN release=$(grep -v '^\s*#' /opt/comfyui.txt | grep . | head -1); lock=/opt/locks/$TORCH.txt; \
    if [ "$TORCH" = preinstalled ]; then \
      python3 -c "import torch, torchvision; print('torch==' + torch.__version__); print('torchvision==' + torchvision.__version__)" > /opt/engine.lock 2>/dev/null || : > /opt/engine.lock; fi; \
    if [ ! -f "$lock" ]; then touch /opt/engine.lock; \
    elif grep -qx "# for ComfyUI $release" "$lock" || ! grep -q '^# for ComfyUI ' "$lock"; then grep -v '^#' "$lock" >> /opt/engine.lock; \
    else echo "ComfyUI $release is not the release these versions were worked out for: only PyTorch is held."; \
      grep -E '^(torch|torchvision|torchaudio)==' "$lock" >> /opt/engine.lock || true; fi
ENV PIP_CONSTRAINT=/opt/engine.lock
# PyTorch comes from its own index for this hardware, beside PyPI (every pip install in this image)
RUN [ "$TORCH" = preinstalled ] || pip config --global set global.extra-index-url "https://download.pytorch.org/whl/$TORCH"
# downloads are kept between builds (cache mounts: outside the image), so a rebuild fetches only what's new
RUN --mount=type=cache,target=/root/.cache/pip --mount=type=cache,target=/var/cache/pinned \
    sh /opt/pinned.sh comfyui /opt/engine.lock /opt/comfyui.txt -- sh -c '\
      if [ "$TORCH" != preinstalled ]; then pip install torch torchvision torchaudio; fi && pip install -r requirements.txt'

COPY install_nodes.sh /opt/
COPY --from=config packs.txt /opt/packs.txt
RUN --mount=type=cache,target=/root/.cache/pip --mount=type=cache,target=/var/cache/packs --mount=type=cache,target=/var/cache/pinned \
    sh /opt/pinned.sh packs /opt/engine.lock /opt/comfyui.txt /opt/packs.txt -- \
    sh /opt/install_nodes.sh /opt/packs.txt /opt/comfyui/custom_nodes /var/cache/packs

# your own packs (custom_nodes/ here, as in ComfyUI: copied or cloned in by you), built in like the others; one the
# list above has already is left as listed
COPY --from=local . /opt/local_nodes/
RUN --mount=type=cache,target=/root/.cache/pip --mount=type=cache,target=/var/cache/pinned \
    cat /opt/local_nodes/*/requirements.txt > /tmp/local.txt 2>/dev/null; \
    sh /opt/pinned.sh local /opt/engine.lock /opt/comfyui.txt /opt/packs.txt /tmp/local.txt -- sh -c '\
    for d in /opt/local_nodes/*/; do [ -d "$d" ] || continue; n=$(basename "$d"); t=/opt/comfyui/custom_nodes/$n; \
      if [ -e "$t" ]; then echo "custom_nodes/$n: in the list already"; continue; fi; \
      cp -r "$d" "$t" && rm -rf "$t/.git" && if [ -f "$t/requirements.txt" ] && ! pip install -r "$t/requirements.txt"; then \
        echo "NOT INSTALLED: custom_nodes/$n. Its requirements do not fit the versions this engine is built with."; \
        printf "%s\t\n" "custom_nodes/$n" >> /opt/comfyui/packs_failed.txt; rm -rf "$t"; fi; done'; \
    rm -rf /opt/local_nodes
# ComfyShelf's part: every task's progress and previews to ComfyShelf too, wherever it was queued
COPY comfyshelf_live /opt/comfyui/custom_nodes/comfyshelf_live
# Inspect's checkers: a vision model asked about an image, and people, hands and faces counted
COPY comfyshelf_inspect /opt/comfyui/custom_nodes/comfyshelf_inspect
# Keep as artifact: a step's pictures kept beside the final image, outside the gallery
COPY comfyshelf_artifacts /opt/comfyui/custom_nodes/comfyshelf_artifacts
# Long videos: Wan parts that continue each other (Stable Video Infinity), and parts joined without a seam
COPY comfyshelf_video /opt/comfyui/custom_nodes/comfyshelf_video
# Photographs: a photograph kept as it is, with the colours and tones of a restored picture of it
COPY comfyshelf_photo /opt/comfyui/custom_nodes/comfyshelf_photo
COPY comfyshelf_gguf /opt/comfyui/custom_nodes/comfyshelf_gguf
# TEMPORARY: undoes the colour cast of videos trimmed before 2026-12-20 (remove once those are repaired)
COPY comfyshelf_repair /opt/comfyui/custom_nodes/comfyshelf_repair
# the engine runs as your user (compose): packs may write their own config files next to themselves
RUN chmod -R a+rwX /opt/comfyui/custom_nodes
COPY start.sh /opt/start.sh
# where things live: models (yours, read-only), and the engine's own output, input and user folders
ENV HOST=127.0.0.1 PORT=8288 MODELS=/models DATA=/comfy HOME=/tmp \
    HW_ARGS="--cpu" COMFY_ARGS="--preview-method taesd --use-pytorch-cross-attention" \
    MALLOC_TRIM_THRESHOLD_=65536 OMP_NUM_THREADS=4 MKL_NUM_THREADS=4
CMD ["sh", "/opt/start.sh"]
