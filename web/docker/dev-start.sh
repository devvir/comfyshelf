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
# The page is served file by file as it is edited (Vite's development server), as it always was.
#
# WEB_BUILT=1 ./shelf dev builds the page once, here, and serves it as built instead: a handful of files, kept by the
# browser, the same until the next start. A page that cannot be built or served so is served the usual way.
if [ "${WEB_BUILT:-0}" = 1 ]; then
  OUT=/tmp/comfyshelf-page   # (not in the folder mounted from the machine: nothing of this is left among its files)
  echo "Building the page..."
  set +e
  if npx vite build --outDir "$OUT" --emptyOutDir; then
    npx vite preview --outDir "$OUT" --host "${WEB_HOST:-127.0.0.1}" --port "${WEB_PORT:-8765}" --strictPort
    echo "The built page stopped being served ($?). Serving the page as it is edited instead."
  else
    echo "The page could not be built. Serving it as it is edited instead."
  fi
fi
exec npm run dev
