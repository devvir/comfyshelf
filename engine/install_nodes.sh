#!/bin/sh
# install_nodes.sh LIST INTO [CACHE]: each line of LIST is a git URL and the commit to install (# comments); each
# pack goes into INTO at that commit, with its requirements. With CACHE (kept between builds), each repository is
# fetched once and then only what's new in it, so adding a pack costs that pack only. A pack whose requirements pip
# refuses (they ask for another version of a package than the engine is built with) is left out and named in INTO/../packs_failed.txt:
# the engine is still built, with the other packs.
set -e
list=$1; into=$2; cache=$3
grep -v '^\s*#' "$list" | while read -r url commit; do
  [ -z "$url" ] && continue
  dir="$into/$(basename "$url" .git)"
  if [ -n "$cache" ]; then
    repo="$cache/$(printf %s "$url" | { md5sum 2>/dev/null || md5; } | cut -c1-16)"   # md5: macOS (engine/native.sh)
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
  if [ -f "$dir/requirements.txt" ] && ! pip install -r "$dir/requirements.txt" > /tmp/pack.log 2>&1; then
    tail -n 20 /tmp/pack.log
    echo "NOT INSTALLED: $url. Its requirements do not fit the versions this engine is built with."
    printf '%s\t%s\n' "$url" "$(grep -i '^ERROR' /tmp/pack.log | tail -n 1)" >> "$into/../packs_failed.txt"
    rm -rf "$dir"
  fi
done
