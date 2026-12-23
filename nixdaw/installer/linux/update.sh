#!/usr/bin/env bash
# Get the newest builder from GitHub and install it over this one. Your settings stay.
#   update.sh [--yes]
set -euo pipefail
target=$(cd "$(dirname "$0")/../.." && pwd -P)
if [ "$(git -C "$target" rev-parse --show-toplevel 2>/dev/null)" != "$target" ]; then
  echo "Stopped: $target is part of a clone of the whole project. Run git pull there instead." >&2
  exit 1
fi
if "$target/installer/linux/start.sh" --address >/dev/null 2>&1; then
  echo "Stopped: the builder is running. Close it first (Ctrl+C in its window)." >&2
  exit 1
fi
echo "Installed: version $(cat "$target/VERSION")"
exec bash "$target/installer/linux/get.sh" --target "$target" "$@"
