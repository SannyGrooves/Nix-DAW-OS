#!/usr/bin/env bash
# Boot the test ISO in QEMU and check it. Needs about 6 GB of free memory; far quicker with /dev/kvm.
set -euo pipefail
cd "$(dirname "$0")/.."
nix=(nix --extra-experimental-features "nix-command flakes")

python3 tools/studio/pipeline.py plugins
"${nix[@]}" build .#iso-test -o result-test
ovmf=$("${nix[@]}" build .#ovmf --no-link --print-out-paths)
qemu=$("${nix[@]}" build .#qemu --no-link --print-out-paths)

exec python3 tests/smoke.py result-test/iso/*.iso \
  --ovmf "$ovmf" --qemu "$(echo "$qemu" | head -1)/bin/qemu-system-x86_64" "$@"
