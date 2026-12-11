# The builder: rebuilds and restarts the engine when its node packs or ComfyUI's version change (the Manager's
# Apply), so the engine stays an image built from a list, never changed while it runs. It reaches Docker through
# its socket, and listens on 127.0.0.1 only. It also runs ./shelf import for the Manager (coreutils: chroot as you).
FROM docker:29.10.0-cli@sha256:34507eb5069d8be82c95dd3b6987d4250fd5fee49b82e2509b7d7a7030740d6d
RUN apk add --no-cache python3 coreutils
COPY builder.py /opt/builder.py
CMD ["python3", "/opt/builder.py"]
