#!/usr/bin/env bash
# Build the ISO and copy it, with a checksum, to a folder.
#   scripts/build-iso.sh                              -> ./dist
#   scripts/build-iso.sh /mnt/c/Users/you/Downloads   -> straight to Windows (from WSL)
set -euo pipefail
cd "$(dirname "$0")/.."
out=${1:-dist}
nix=(nix --extra-experimental-features "nix-command flakes")

# A flake inside a git repository only sees files that git tracks.
if git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  git add -A -- profile.json payload branding
fi

python3 tools/studio/pipeline.py plugins
"${nix[@]}" build .#iso -o result-iso
iso=$(readlink -f result-iso/iso/*.iso)
name=$(basename "$iso")
mkdir -p "$out"

# Copy under a temporary name, compare, then rename: a stopped or failed export
# must not leave something that looks like a finished image.
part="$out/$name.part"
trap 'rm -f "$part"' EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
cp --no-preserve=mode,ownership "$iso" "$part"
cmp "$iso" "$part"
mv -f "$part" "$out/$name"
(cd "$out" && sha256sum "$name" >"$name.sha256")
echo "ISO:      $out/$name"
echo "Checksum: $out/$name.sha256"
