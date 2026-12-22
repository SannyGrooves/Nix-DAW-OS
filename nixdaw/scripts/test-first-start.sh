#!/usr/bin/env bash
# Build a small ISO with installers that DAW-OS runs by itself, start it and see that it does.
# Works in a copy, so your own profile.json stays as it is. PARTS="corefonts" adds Windows parts.
set -euo pipefail
cd "$(dirname "$0")/.."
nix=(nix --extra-experimental-features "nix-command flakes")
out=${OUT:-$PWD/test-output/first-start}
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

git ls-files -z | tar --null -T - -cf - | tar -C "$work" -xf -
cd "$work"
"${nix[@]}" build --impure --out-link "$work/installers" --expr \
  "import $work/tests/installers.nix { pkgs = (builtins.getFlake \"path:$work\").inputs.nixpkgs.legacyPackages.x86_64-linux; }"
mkdir -p payload/plugins
cp -L installers/* payload/plugins/
rm installers
python3 - <<'P'
import hashlib, json, os
profile = json.load(open("profile.json"))
profile["audio"].update(daws=[], plugins=[])
profile["iso"] = {"compression": "fast"}
sha = lambda file: hashlib.sha256(open("payload/plugins/" + file, "rb").read()).hexdigest()
profile["plugins"] = [
    {"name": "Test Delay", "file": "delay.exe", "sha256": sha("delay.exe"), "firstStart": True, "target": "both"},
    {"name": "Test Reverb", "file": "reverb.msi", "sha256": sha("reverb.msi"), "firstStart": True},
    {"name": "Odd", "file": "odd.exe", "sha256": sha("odd.exe"), "firstStart": True},
]
profile["windows"] = {"enable": True, "vstBridge": True, "parts": os.environ.get("PARTS", "").split()}
json.dump(profile, open("profile.json", "w"), indent=2)
P
git init -q
git add -A
scripts/test-iso.sh --quick --out "$out" "$@"
