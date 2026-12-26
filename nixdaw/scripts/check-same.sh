#!/usr/bin/env bash
# Do today's settings still give the same system? Builds nothing.
#   scripts/check-same.sh [COMMIT]        default: origin/main
# Compares the plan of the ISO and of an installed system with those of an earlier commit, with
# the settings of that commit. Nix names a plan after everything in it, so the same name means
# the same image. The ISO carries its own source, which always differs; that is left out.
# "different" is no mistake by itself: a repaired program on the image also gives another plan.
set -euo pipefail
cd "$(dirname "$0")/.."
base=${1:-origin/main}
nix=(nix --extra-experimental-features "nix-command flakes")
git rev-parse --verify --quiet "$base^{commit}" >/dev/null || { echo "There is no commit $base. Try: git fetch origin main" >&2; exit 2; }
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

mkdir "$work/before" "$work/now"
prefix=$(git rev-parse --show-prefix)
git -C "$(git rev-parse --show-toplevel)" archive "$base:${prefix%/}" | tar -x -C "$work/before"
git ls-files -z --cached --others --exclude-standard | tar --null --ignore-failed-read -T - -cf - 2>/dev/null | tar -x -C "$work/now"
cp "$work/before/profile.json" "$work/now/profile.json"

plan() { # folder, system, what
  local source=""
  [ "$2" != iso ] || source='environment.etc."nixdaw/flake".source = lib.mkForce "/etc/hostname";'
  "${nix[@]}" eval --raw "path:$work/$1#nixosConfigurations.$2" \
    --apply "s: (s.extendModules { modules = [ ({ lib, ... }: { $source }) ]; }).config.system.build.$3.drvPath" 2>"$work/log" ||
    { tail -5 "$work/log" >&2; echo "The plan of $2 ($1) could not be made." >&2; exit 2; }
}

different=0
for pair in iso:isoImage installed:toplevel; do
  system=${pair%:*}
  before=$(plan before "$system" "${pair#*:}")
  now=$(plan now "$system" "${pair#*:}")
  if [ "$before" = "$now" ]; then
    echo "same       $system"
  else
    echo "different  $system"
    echo "           before $before"
    echo "           now    $now"
    different=1
  fi
done
exit $different
