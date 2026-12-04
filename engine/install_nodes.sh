#!/bin/sh
# Each line of the list: a git URL and the commit to install (# comments). Each pack's requirements with it.
set -e
list=$1; into=$2
grep -v '^\s*#' "$list" | while read -r url commit; do
  [ -z "$url" ] && continue
  dir="$into/$(basename "$url" .git)"
  git clone --quiet "$url" "$dir"
  git -C "$dir" checkout --quiet "$commit"
  rm -rf "$dir/.git"
  [ -f "$dir/requirements.txt" ] && pip install --no-cache-dir -r "$dir/requirements.txt"
done
