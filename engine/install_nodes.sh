#!/bin/sh
# install_nodes.sh LIST INTO [CACHE]: each line of LIST is a git URL and the commit to install (# comments); each
# pack goes into INTO at that commit, with its requirements. With CACHE (kept between builds), each repository is
# fetched once and then only what's new in it, so adding a pack costs that pack only.
set -e
list=$1; into=$2; cache=$3
grep -v '^\s*#' "$list" | while read -r url commit; do
  [ -z "$url" ] && continue
  dir="$into/$(basename "$url" .git)"
  if [ -n "$cache" ]; then
    repo="$cache/$(printf %s "$url" | md5sum | cut -c1-16)"
    [ -d "$repo" ] || git clone --quiet --no-checkout "$url" "$repo"
    git -C "$repo" cat-file -e "$commit^{commit}" 2>/dev/null || git -C "$repo" fetch --quiet origin
    git -C "$repo" cat-file -e "$commit^{commit}" 2>/dev/null || git -C "$repo" fetch --quiet origin "$commit"
    git clone --quiet --shared --no-checkout "$repo" "$dir"
    git -C "$dir" checkout --quiet "$commit"
    git -C "$dir" submodule update --quiet --init --recursive 2>/dev/null || true
  else
    git clone --quiet "$url" "$dir"
    git -C "$dir" checkout --quiet "$commit"
  fi
  rm -rf "$dir/.git"
  if [ -f "$dir/requirements.txt" ]; then pip install -r "$dir/requirements.txt"; fi
done
