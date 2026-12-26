FROM python:3.12.16-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
# a slow or dropping network: pip waits longer and tries again more before a build fails
ENV PIP_DEFAULT_TIMEOUT=60 PIP_RETRIES=10
WORKDIR /srv
# Every package at the exact version requirements.lock names (tools/locks.sh writes it from requirements.txt): the
# image is the same whenever it is built. PyTorch is the CPU build, from its own index (about 200 MB, instead of
# 2+ GB with CUDA). pip check: the versions fit together. pip's downloads stay in a build cache, out of the image:
# a rebuild after one package changes fetches only that one.
COPY requirements.lock .
RUN --mount=type=cache,target=/root/.cache/pip pip install --no-deps --extra-index-url https://download.pytorch.org/whl/cpu -r requirements.lock && pip check
COPY app ./app
COPY templates ./templates
COPY extensions ./extensions
# the shipped templates' specs: a template made in parts of a video is built again for each video's length
COPY tools/__init__.py tools/templates.py tools/subgraphs.py ./tools/
COPY tools/template_specs ./tools/template_specs
EXPOSE 8764
ENTRYPOINT ["python", "-m", "app"]
CMD ["serve"]
