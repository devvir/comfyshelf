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
# What the dev server prepared of the packages (node_modules/.vite) lasts in that volume too, and nothing checks it: a
# file cut short there (the disk was full once while it was written) leaves a page that never gets past "Starting
# ComfyShelf", with everything else running. A start prepares it again: a few seconds, once.
rm -rf node_modules/.vite
exec npm run dev
