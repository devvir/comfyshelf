FROM python:3.15.3-slim@sha256:b70a7fb3e60ceaf202ec9643be7d05cfddd334840ec58c54cda64242d743e41d
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /srv
# Every package at the exact version requirements.lock names (tools/locks.sh writes it from requirements.txt): the
# image is the same whenever it is built. PyTorch is the CPU build, from its own index (about 200 MB, instead of
# 2+ GB with CUDA). pip check: the versions fit together.
COPY requirements.lock .
RUN pip install --no-cache-dir --no-deps --extra-index-url https://download.pytorch.org/whl/cpu -r requirements.lock && pip check
COPY app ./app
COPY templates ./templates
EXPOSE 8764
ENTRYPOINT ["python", "-m", "app"]
CMD ["serve"]
