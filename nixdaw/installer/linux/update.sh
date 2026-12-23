#!/usr/bin/env bash
# Get the newest builder from GitHub and install it over this one. Your settings stay.
#   update.sh [--yes]
set -euo pipefail
target=$(cd "$(dirname "$0")/../.." && pwd -P)
from=${IDB_REPOSITORY:-https://github.com/SannyGrooves/Nix-DAW-OS}
if [ "$(git -C "$target" rev-parse --show-toplevel 2>/dev/null)" != "$target" ]; then
  echo "Stopped: $target is part of a clone of the whole project. Run git pull there instead." >&2
  exit 1
fi
if "$target/installer/linux/start.sh" --address >/dev/null 2>&1; then
  echo "Stopped: the builder is running. Close it first (Ctrl+C in its window)." >&2
  exit 1
fi
new=$(mktemp -d)
trap 'rm -rf "$new"' EXIT
echo "Downloading from $from"
# Only the folder of the builder: the pictures in the rest of the project are much larger.
git clone -q --depth 1 --filter=blob:none --sparse "$from" "$new/project"
git -C "$new/project" sparse-checkout set nixdaw
echo "Installed: $(cat "$target/VERSION"). Downloaded: $(cat "$new/project/nixdaw/VERSION")."
bash "$new/project/nixdaw/installer/linux/install.sh" --target "$target" "$@"
exit  # the installer replaced this file; bash must not read on
