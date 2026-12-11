FROM python:3.15.0-slim@sha256:f5b92f2a669a4c347044f29367f31983280b648250ca94dea66f98c53bc87e58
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
