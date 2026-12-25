#!/usr/bin/env bash
# Download the newest builder and install it, or update the one that is there:
#   curl -fsSL https://raw.githubusercontent.com/SannyGrooves/Nix-DAW-OS/main/nixdaw/installer/linux/get.sh | bash
# It uses a temporary folder, so a clone you already have is left alone. Options go to install.sh.
set -euo pipefail

main() { # one function, so that bash has read everything before it starts
  local from=${IDB_REPOSITORY:-https://github.com/SannyGrooves/Nix-DAW-OS}
  if ! command -v git >/dev/null; then
    command -v apt-get >/dev/null || { echo "Stopped: install Git first." >&2; exit 1; }
    echo "Git is needed and gets installed. This may ask for your password."
    sudo apt-get update -qq
    sudo apt-get install -y -qq git
  fi
  # Not in /tmp: that is often a part of the memory, and small.
  mkdir -p "$HOME/.cache"
  new=$(mktemp -d "$HOME/.cache/iso-daw-builder.XXXXXX")
  trap 'rm -rf "$new"' EXIT
  echo "Downloading from $from"
  # Only the folder of the builder: the pictures in the rest of the project are much larger.
  git clone -q --depth 1 --filter=blob:none --sparse "$from" "$new/project"
  git -C "$new/project" sparse-checkout set nixdaw
  echo "Downloaded: version $(cat "$new/project/nixdaw/VERSION")"
  bash "$new/project/nixdaw/installer/linux/install.sh" "$@"
  exit # an update replaces this file; bash must not read on
}
main "$@"
