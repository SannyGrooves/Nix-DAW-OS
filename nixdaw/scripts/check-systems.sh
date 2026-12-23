#!/usr/bin/env bash
# Evaluate every system with the settings that change the most. Builds nothing; takes minutes.
set -euo pipefail
cd "$(dirname "$0")/.."
nix=(nix --extra-experimental-features "nix-command flakes")
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

try() { # name, system, changes to profile.json as Python
  local dir="$work/$1"
  mkdir "$dir"
  cp -r flake.nix flake.lock profile.json lib modules hosts pkgs tests patches payload branding tools scripts "$dir/"
  python3 - "$dir/profile.json" "$3" <<'PY'
import json, sys
path, change = sys.argv[1:]
p = json.load(open(path))
exec(change)
json.dump(p, open(path, "w"))
PY
  if "${nix[@]}" eval --raw "path:$dir#nixosConfigurations.$2.config.system.build.toplevel.drvPath" >/dev/null 2>"$work/log"; then
    echo "ok      $1"
  else
    echo "FAILED  $1"
    tail -20 "$work/log"
    return 1
  fi
}

try live iso "pass"
try test iso-test "pass"
try installed installed "pass"
try jack2 iso "p['audio']['server'] = 'jack2'"
try automatic installed "p['tuning'].update(power='automatic')"
try plain iso "p['windows']['enable'] = False; p['tuning'].update(power='automatic', dawMode=False); p['tray']['latencyChecker'] = False"
colours="['1e1e2e','181825','313244','45475a','585b70','cdd6f4','f5e0dc','b4befe','f38ba8','fab387','f9e2af','a6e3a1','94e2d5','89b4fa','cba6f7','f2cdcd']"
try theme iso "p['theme'] = {'mode': 'dark', 'accent': '#89B4FA', 'colors': $colours, 'font': 'Figtree', 'panelSize': 'large'}; p['icons'] = {'set': 'daw-os'}"
try dolphin iso "p['fileManager'] = 'dolphin'; p['taskbar']['pinned'][0] = 'org.kde.dolphin'"
try old-profile installed "del p['fileManager']; p['taskbar']['pinned'][0] = 'org.kde.dolphin'"
try dutch installed "p['locale'].update(language='nl_NL', keyboard='us:intl')"
try latest installed "p['kernel'] = 'latest'"
try realtime installed "p['kernel'] = 'realtime'"
