#!/bin/sh
# The development page's start (Dockerfile.dev). The packages live in a volume that lasts from one start to the next,
# so a package-lock.json changed since (a package added by an update) is installed first: node_modules/.lock-sha
# says which lock they were installed from.
set -e
cd /web
if [ "$(cat node_modules/.lock-sha 2>/dev/null)" != "$(sha256sum package-lock.json | cut -d' ' -f1)" ]; then
  echo "Installing the packages that changed in the page..."
  npm ci --no-audit --no-fund && sha256sum package-lock.json | cut -d' ' -f1 > node_modules/.lock-sha
fi
# The page is built once, here, and served as built: one file of code, fetched once and kept by the browser. That
# is what somebody using the machine needs, from a phone as well: the same page until the next start.
#
# WEB_LIVE=1 ./shelf dev serves it file by file as it is edited instead (Vite's development server). That is for
# writing the page, and only that: it compiles on request, sends hundreds of files, and reloads the page whenever a
# file changes or it finds a package it had not prepared. Used from a phone through an update, the page came and went.
if [ "${WEB_LIVE:-0}" = 1 ]; then
  exec npm run dev
fi
OUT=/tmp/comfyshelf-page   # (not in the folder mounted from the machine: nothing of this is left among its files)
echo "Building the page..."
# A page that cannot be built or served this way is still served: the development server, as before. A machine
# reached only through this page is not left without one.
set +e
if npx vite build --outDir "$OUT" --emptyOutDir; then
  npx vite preview --outDir "$OUT" --host "${WEB_HOST:-127.0.0.1}" --port "${WEB_PORT:-8765}" --strictPort
  echo "The built page stopped being served ($?). Serving the page as it is edited instead."
else
  echo "The page could not be built. Serving it as it is edited instead."
fi
exec npm run dev
