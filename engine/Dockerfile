# The engine: ComfyUI's backend at a release, with custom node packs, all built into the image. Which release
# and which packs: the config build context (DATA_DIR/engine: comfyui.txt, packs.txt; first made from this
# folder's comfyui.txt and custom_nodes.txt, then changed by the Manager, which has the image rebuilt).
# ComfyShelf is its only frontend; ComfyUI's own stays reachable on its port, for comparing.
# TORCH picks PyTorch's build for the hardware: cpu (default), xpu (Intel Arc), cu128 (NVIDIA).
FROM python:3.12-slim

ARG TORCH=cpu
RUN apt-get update && apt-get install -y --no-install-recommends git libgl1 libglib2.0-0 && rm -rf /var/lib/apt/lists/*
COPY --from=config comfyui.txt /opt/comfyui.txt
RUN v=$(grep -v '^\s*#' /opt/comfyui.txt | grep . | head -1) && git init -q /opt/comfyui \
 && git -C /opt/comfyui fetch -q --depth 1 https://github.com/Comfy-Org/ComfyUI "$v" && git -C /opt/comfyui checkout -q FETCH_HEAD \
 && rm -rf /opt/comfyui/.git
WORKDIR /opt/comfyui
RUN pip install --no-cache-dir torch torchvision torchaudio --index-url https://download.pytorch.org/whl/${TORCH} \
 && pip install --no-cache-dir -r requirements.txt

COPY install_nodes.sh /opt/
COPY --from=config packs.txt /opt/packs.txt
RUN sh /opt/install_nodes.sh /opt/packs.txt /opt/comfyui/custom_nodes

COPY start.sh /opt/start.sh
# where things live: models (yours, read-only), and the engine's own output, input and user folders
ENV HOST=127.0.0.1 PORT=8288 MODELS=/models DATA=/comfy HOME=/tmp \
    COMFY_ARGS="--cpu --preview-method taesd --use-pytorch-cross-attention" \
    MALLOC_TRIM_THRESHOLD_=65536 OMP_NUM_THREADS=4 MKL_NUM_THREADS=4
CMD ["sh", "/opt/start.sh"]
