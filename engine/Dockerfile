# The engine: ComfyUI's backend at a pinned release, with the custom node packs in custom_nodes.txt, all built
# into the image. ComfyShelf is its only frontend; ComfyUI's own stays reachable on its port, for comparing.
# TORCH picks PyTorch's build for the hardware: cpu (default), xpu (Intel Arc), cu128 (NVIDIA).
FROM python:3.12-slim

ARG COMFYUI_VERSION=v0.47.2
ARG TORCH=cpu
RUN apt-get update && apt-get install -y --no-install-recommends git libgl1 libglib2.0-0 && rm -rf /var/lib/apt/lists/*
RUN git clone --depth 1 --branch ${COMFYUI_VERSION} https://github.com/Comfy-Org/ComfyUI /opt/comfyui
WORKDIR /opt/comfyui
RUN pip install --no-cache-dir torch torchvision torchaudio --index-url https://download.pytorch.org/whl/${TORCH} \
 && pip install --no-cache-dir -r requirements.txt

COPY custom_nodes.txt install_nodes.sh /opt/
RUN sh /opt/install_nodes.sh /opt/custom_nodes.txt /opt/comfyui/custom_nodes

COPY start.sh /opt/start.sh
# where things live: models (yours, read-only), and the engine's own output, input and user folders
ENV HOST=127.0.0.1 PORT=8288 MODELS=/models DATA=/comfy HOME=/tmp \
    COMFY_ARGS="--cpu --preview-method taesd --use-pytorch-cross-attention" \
    MALLOC_TRIM_THRESHOLD_=65536 OMP_NUM_THREADS=4 MKL_NUM_THREADS=4
CMD ["sh", "/opt/start.sh"]
