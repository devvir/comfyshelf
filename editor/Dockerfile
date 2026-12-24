# The video editor, a service of its own: Python, MLT (melt), FFmpeg and frei0r, with the editor's code. The image runs
# the editor's tests while it is built, renders checked frame by frame included: only an image that passes them exists.
FROM python:3.12.16-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016 AS editor
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 DEBIAN_FRONTEND=noninteractive
ENV PIP_DEFAULT_TIMEOUT=60 PIP_RETRIES=10
# System packages from Debian's archive as it was on one day (snapshot.debian.org never changes a day's archive): the
# same MLT, FFmpeg and frei0r whenever the image is built. Moving to newer ones is changing this date.
ARG DEBIAN_SNAPSHOT=20261215T000000Z
RUN rm -f /etc/apt/sources.list.d/* /etc/apt/sources.list \
 && for archive in debian debian-security; do \
      suites="trixie trixie-updates"; [ "$archive" = debian-security ] && suites="trixie-security"; \
      printf 'Types: deb\nURIs: http://snapshot.debian.org/archive/%s/%s\nSuites: %s\nComponents: main\nSigned-By: /usr/share/keyrings/debian-archive-keyring.gpg\nCheck-Valid-Until: no\n\n' \
        "$archive" "$DEBIAN_SNAPSHOT" "$suites" >> /etc/apt/sources.list.d/snapshot.sources; \
    done \
 && apt-get -o Acquire::Retries=5 update \
 && apt-get install -y --no-install-recommends melt libmlt-data frei0r-plugins ffmpeg libgl1 libglib2.0-0 \
      fontconfig fonts-dejavu-core fonts-dejavu-extra \
 && rm -rf /var/lib/apt/lists/*
WORKDIR /srv
COPY requirements.lock .
RUN --mount=type=cache,target=/root/.cache/pip pip install --no-deps -r requirements.lock && pip check
COPY reel ./reel
EXPOSE 8290
ENTRYPOINT ["python", "-m", "reel"]

# the tests, on exactly what ships
FROM editor AS tested
COPY requirements-test.lock .
RUN --mount=type=cache,target=/root/.cache/pip pip install --no-deps -r requirements-test.lock
COPY tests ./tests
RUN python -m pytest tests -q -p no:cacheprovider && touch /tested

# what ships: the editor image, built only after its tests passed
FROM editor
COPY --from=tested /tested /tested
