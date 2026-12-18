# The builder: rebuilds and restarts the engine when its node packs or ComfyUI's version change (the Manager's
# Apply), so the engine stays an image built from a list, never changed while it runs. It reaches Docker through
# its socket, and listens on 127.0.0.1 only. It also runs ./shelf import for the Manager (coreutils: chroot as you).
FROM docker:29.10.1-cli@sha256:960ff7847fdf81be967b26b92fb38d89a2c887452d9c4e235e82b39737183967
RUN apk add --no-cache python3 coreutils
COPY builder.py to_host.py /opt/
CMD ["python3", "/opt/builder.py"]
