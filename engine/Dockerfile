# The engine: ComfyUI's backend at a release, with custom node packs, all built into the image. Which release
# and which packs: the config build context (DATA_DIR/engine: comfyui.txt, packs.txt; first made from this
# folder's comfyui.txt and custom_nodes.txt, then changed by the Manager, which has the image rebuilt).
# ComfyShelf is its only frontend; ComfyUI's own stays reachable on its port, for comparing.
# For the machine's GPU (./shelf finds it and sets these): BASE, an image with the GPU's runtime (Intel's,
# AMD's), and TORCH, PyTorch's build: cpu, xpu (Intel), cu132 or cu128 (NVIDIA), or "preinstalled" (the base has it).
ARG BASE=python:3.12-slim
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
 && git -C /opt/comfyui fetch -q --depth 1 https://github.com/Comfy-Org/ComfyUI "$v" && git -C /opt/comfyui checkout -q FETCH_HEAD \
 && rm -rf /opt/comfyui/.git
WORKDIR /opt/comfyui
# PyTorch at the versions named for this hardware (locks/, the same on every machine; no file: the newest). They
# are constraints for every pip install in this image, so a node pack cannot replace PyTorch with another version.
COPY locks/ /opt/locks/
# (a base that brings its own PyTorch, AMD's: the versions it has, so no pack replaces them with another build)
RUN cp "/opt/locks/$TORCH.txt" /opt/torch.lock 2>/dev/null \
 || python3 -c "import torch, torchvision; print('torch==' + torch.__version__); print('torchvision==' + torchvision.__version__)" > /opt/torch.lock 2>/dev/null \
 || : > /opt/torch.lock
ENV PIP_CONSTRAINT=/opt/torch.lock
# downloads are kept between builds (cache mounts: outside the image), so a rebuild fetches only what's new
RUN --mount=type=cache,target=/root/.cache/pip \
    if [ "$TORCH" != preinstalled ]; then \
      pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/${TORCH}; fi \
 && pip install -r requirements.txt

COPY install_nodes.sh /opt/
COPY --from=config packs.txt /opt/packs.txt
RUN --mount=type=cache,target=/root/.cache/pip --mount=type=cache,target=/var/cache/packs \
    sh /opt/install_nodes.sh /opt/packs.txt /opt/comfyui/custom_nodes /var/cache/packs

# your own packs (custom_nodes/ here, as in ComfyUI: copied or cloned in by you), built in like the others; one the
# list above has already is left as listed
COPY --from=local . /opt/local_nodes/
RUN --mount=type=cache,target=/root/.cache/pip \
    for d in /opt/local_nodes/*/; do [ -d "$d" ] || continue; n=$(basename "$d"); t=/opt/comfyui/custom_nodes/$n; \
      if [ -e "$t" ]; then echo "custom_nodes/$n: in the list already"; continue; fi; \
      cp -r "$d" "$t" && rm -rf "$t/.git" && if [ -f "$t/requirements.txt" ] && ! pip install -r "$t/requirements.txt"; then \
        echo "NOT INSTALLED: custom_nodes/$n. Its requirements cannot be met with this engine's PyTorch."; \
        printf '%s\t\n' "custom_nodes/$n" >> /opt/comfyui/packs_failed.txt; rm -rf "$t"; fi; done; \
    rm -rf /opt/local_nodes
# ComfyShelf's part: every task's progress and previews to ComfyShelf too, wherever it was queued
COPY comfyshelf_live /opt/comfyui/custom_nodes/comfyshelf_live
# the engine runs as your user (compose): packs may write their own config files next to themselves
RUN chmod -R a+rwX /opt/comfyui/custom_nodes
COPY start.sh /opt/start.sh
# where things live: models (yours, read-only), and the engine's own output, input and user folders
ENV HOST=127.0.0.1 PORT=8288 MODELS=/models DATA=/comfy HOME=/tmp \
    HW_ARGS="--cpu" COMFY_ARGS="--preview-method taesd --use-pytorch-cross-attention" \
    MALLOC_TRIM_THRESHOLD_=65536 OMP_NUM_THREADS=4 MKL_NUM_THREADS=4
CMD ["sh", "/opt/start.sh"]
