# HADM (Human Artifact Detection Models, github.com/wangkaihong/HADM): boxes around malformed body parts, served to
# the engine's ShelfHADM node (serve.py). Its own image, because it needs an older detection stack than the engine.
# Built and started only when root turns it on (./shelf hadm on, or Tools > Inspect); its weights are downloaded
# into the models folder (hadm/) from its authors' links.
#
# The project has no licence: it is fetched from its authors' repository on this machine, and used as its README
# describes. xformers and apex are left out: they are optional (plain PyTorch does the same). patch.py says what
# else is changed for today's packages.
FROM python:3.12.16-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016
ENV PIP_DEFAULT_TIMEOUT=60 PIP_RETRIES=10
RUN apt-get update && apt-get install -y --no-install-recommends git g++ libgl1 libglib2.0-0 && rm -rf /var/lib/apt/lists/*
ARG HADM_COMMIT=d09f66758e169a9271efadf6233c7bb912eb1a9e
RUN git clone https://github.com/wangkaihong/HADM /opt/hadm && git -C /opt/hadm checkout -q $HADM_COMMIT && rm -rf /opt/hadm/.git
COPY requirements.txt /opt/requirements.txt
RUN --mount=type=cache,target=/root/.cache/pip pip install --extra-index-url https://download.pytorch.org/whl/cpu -r /opt/requirements.txt
COPY patch.py /opt/patch.py
RUN --mount=type=cache,target=/root/.cache/pip python /opt/patch.py /opt/hadm && pip install --no-build-isolation --no-deps /opt/hadm \
 && python -c "import detectron2._C, detectron2.modeling, detectron2.model_zoo"   # detectron2 also lists tools for training (black, tensorboard...): not here
COPY serve.py /opt/serve.py
# no thread count: PyTorch uses every physical core of the processor (HADM_THREADS, read by serve.py, sets fewer)
ENV PORT=8290 MODELS=/models HOME=/tmp PYTHONUNBUFFERED=1
CMD ["python", "/opt/serve.py"]
