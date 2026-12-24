#!/bin/sh
# The development page's start (Dockerfile.dev). The packages live in volumes that last from one start to the next,
# so a package-lock.json changed since (a package added by an update) is installed first: node_modules/.lock-sha
# says which lock each was installed from.
set -e
fresh() {  # fresh DIR: whether DIR's packages were installed from its package-lock.json
  [ "$(cat "$1/node_modules/.lock-sha" 2>/dev/null)" = "$(sha256sum "$1/package-lock.json" | cut -d' ' -f1)" ]
}
# The video editor's page is mounted read-only at /editor/web; its packages are one folder up, in /editor/node_modules,
# where Node finds them from its files too. Its package files are copied there, as they are now.
cp /editor/web/package.json /editor/web/package-lock.json /editor/
if ! fresh /editor; then
  echo "Installing the packages that changed in the video editor..."
  (cd /editor && npm ci --omit=dev --no-audit --no-fund && sha256sum package-lock.json | cut -d' ' -f1 > node_modules/.lock-sha)
fi
cd /web
if ! fresh /web; then
  echo "Installing the packages that changed in the page..."
  npm ci --no-audit --no-fund && sha256sum package-lock.json | cut -d' ' -f1 > node_modules/.lock-sha
fi
exec npm run dev
