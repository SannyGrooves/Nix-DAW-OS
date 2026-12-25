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

kde="p['desktop'] = 'plasma'; "

# Which file manager a system really gets: the default program for folders, the parts that come
# with rustyfiles, and the first pin of the taskbar.
files() { # name, changes to profile.json as Python, what is wanted
  try "$1" iso "$2"
  local got
  got=$("${nix[@]}" eval --raw "path:$work/$1#nixosConfigurations.iso.config" --apply 'c:
    let
      names = map (p: p.pname or p.name) c.environment.systemPackages;
      has = n: if builtins.elem n names then "1" else "0";
    in
    "${toString (c.xdg.mime.defaultApplications."inode/directory" or "plasma")} program=${has "rustyfiles"} keys=${has "nixdaw-file-manager-keys"} pin=${builtins.head c.daw.taskbarPins}"')
  [ "$got" = "$3" ] || { echo "FAILED  $1: $got"; return 1; }
  echo "ok      $1: $got"
}

files rustyfiles "pass" "com.rustyfiles.linux.desktop program=1 keys=1 pin=com.rustyfiles.linux"
files nautilus "p['fileManager'] = 'nautilus'" "org.gnome.Nautilus.desktop program=0 keys=0 pin=org.gnome.Nautilus"
files gnome-dolphin "p['fileManager'] = 'dolphin'" "org.kde.dolphin.desktop program=0 keys=0 pin=org.kde.dolphin"
files plasma "$kde" "com.rustyfiles.linux.desktop program=1 keys=1 pin=com.rustyfiles.linux"
# Settings from before RustyFiles pin Dolphin and name no file manager: RustyFiles takes that place.
old="p.pop('fileManager', None); p['taskbar']['pinned'][0] = 'org.kde.dolphin'; "
files old-gnome "$old" "com.rustyfiles.linux.desktop program=1 keys=1 pin=com.rustyfiles.linux"
files old-plasma "$kde$old" "com.rustyfiles.linux.desktop program=1 keys=1 pin=com.rustyfiles.linux"
files dolphin "$kde p['fileManager'] = 'dolphin'" "org.kde.dolphin.desktop program=0 keys=0 pin=org.kde.dolphin"
# TwinDesk: the program, its source for the installer, its ports, and who may run its input helper.
twindesk() { # name, system, changes to profile.json as Python, what is wanted
  try "$1" "$2" "$3"
  local got
  got=$("${nix[@]}" eval --raw "path:$work/$1#nixosConfigurations.$2.config" --apply 'c:
    let
      on = b: if b then "1" else "0";
      names = map (p: p.pname or p.name) c.environment.systemPackages;
    in
    "program=${on (builtins.elem "twindesk" names)} source=${on ((c.environment.etc."nixdaw/inputs".source.entries or { }) ? twindesk)} port=${on (builtins.elem 47800 c.networking.firewall.allowedTCPPorts)} helper=${c.security.wrappers.twindesk-linuxhelper.owner or "none"}"' 2>/dev/null)
  [ "$got" = "$4" ] || { echo "FAILED  $1: $got"; return 1; }
  echo "ok      $1: $got"
}
twindesk no-twindesk iso "pass" "program=0 source=0 port=0 helper=none"
twindesk twindesk iso "p['twinDesk'] = True" "program=1 source=1 port=1 helper=nixos"
twindesk twindesk-installed installed "p['twinDesk'] = True" "program=1 source=0 port=1 helper=studio"
twindesk twindesk-plasma iso "$kde p['twinDesk'] = True" "program=1 source=1 port=1 helper=nixos"
try live iso "pass"
try test iso-test "pass"
try installed installed "pass"
try plasma-installed installed "$kde"

# The desktop, and the MacOSStyle theme on it: the themes and extensions a new user starts with.
desktop() { # name, changes to profile.json as Python, what is wanted
  try "$1" iso "$2"
  local got
  got=$("${nix[@]}" eval --raw "path:$work/$1#nixosConfigurations.iso.config" --apply 'c:
    let
      on = b: if b then "1" else "0";
      look = c.daw.dconf."org/gnome/desktop/interface";
      extensions = map (e: builtins.head (builtins.split "@" e)) c.daw.dconf."org/gnome/shell".enabled-extensions;
    in
    "gnome=${on c.services.desktopManager.gnome.enable} plasma=${on c.services.desktopManager.plasma6.enable}"
    + (if c.services.desktopManager.gnome.enable then
      " ${look.gtk-theme} ${look.icon-theme} ${look.cursor-theme} ${builtins.concatStringsSep "," extensions}"
    else "")')
  [ "$got" = "$3" ] || { echo "FAILED  $1: $got"; return 1; }
  echo "ok      $1: $got"
}
desktop gnome "pass" "gnome=1 plasma=0 adw-gtk3-dark daw-os-glass-dark breeze_cursors dash-to-dock,appindicatorsupport"
desktop kde "$kde" "gnome=0 plasma=1"
desktop whitesur "p['theme']['macStyle'] = 'whitesur'" "gnome=1 plasma=0 WhiteSur-Dark MacTahoe-dark MacTahoe-cursors dash-to-dock,appindicatorsupport,user-theme,blur-my-shell"
desktop tahoe "p['theme'].update(macStyle='tahoe', mode='light')" "gnome=1 plasma=0 MacTahoe-Light MacTahoe-light MacTahoe-cursors dash-to-dock,appindicatorsupport,user-theme,blur-my-shell"
for style in whitesur tahoe; do
  if try "kde-$style" iso "$kde p['theme']['macStyle'] = '$style'" >"$work/refused"; then
    echo "FAILED  $style was built without GNOME"
    exit 1
  fi
  grep -q "made for GNOME" "$work/refused" || { cat "$work/refused"; exit 1; }
  echo "ok      $style on KDE Plasma is refused"
done
try jack2 iso "p['audio']['server'] = 'jack2'"
try automatic installed "p['tuning'].update(power='automatic')"
try plain iso "p['windows']['enable'] = False; p['tuning'].update(power='automatic', dawMode=False); p['tray']['latencyChecker'] = False"
colours="['1e1e2e','181825','313244','45475a','585b70','cdd6f4','f5e0dc','b4befe','f38ba8','fab387','f9e2af','a6e3a1','94e2d5','89b4fa','cba6f7','f2cdcd']"
try plasma-theme iso "$kde p['theme'] = {'mode': 'dark', 'accent': '#89B4FA', 'colors': $colours}"
try theme iso "p['theme'] = {'mode': 'dark', 'accent': '#89B4FA', 'colors': $colours, 'font': 'Figtree', 'panelSize': 'large'}; p['icons'] = {'set': 'daw-os'}"
# The glass effect: which window effect and Plasma style a system starts with.
glass() { # name, changes to profile.json as Python, what is wanted
  try "$1" iso "$2"
  local got
  got=$("${nix[@]}" eval --raw "path:$work/$1#nixosConfigurations.iso.config" --apply 'c:
    let
      names = map (p: p.pname or p.name) c.environment.systemPackages;
      has = n: if builtins.elem n names then "1" else "0";
    in
    "effect=${has "liquid-glass-kwin"} style=${c.daw.plasmaTheme} source=${if (c.environment.etc."nixdaw/inputs".source.entries or { }) ? liquid-glass then "1" else "0"} ${
      builtins.concatStringsSep " " (builtins.filter (l: builtins.isString l && builtins.match "(BlurStrength|Refraction)=.*" l != null)
        (builtins.split "\n" (c.environment.etc."xdg/kwinrc".text or "")))}"')
  [ "$got" = "$3" ] || { echo "FAILED  $1: $got"; return 1; }
  echo "ok      $1: $got"
}
glass clear "$kde" "effect=0 style=default source=0 "
glass glass "$kde p['theme']['glassEffect'] = 'standard'" "effect=1 style=liquid-glass source=1 BlurStrength=3 Refraction=160"
glass glass-sliders "$kde p['theme'].update(glassEffect='standard', glassOptics=70, glassBlur=9)" "effect=1 style=liquid-glass source=1 BlurStrength=9 Refraction=70"
try glass-theme installed "$kde p['theme'] = {'mode': 'light', 'accent': '#89B4FA', 'colors': $colours, 'glassEffect': 'strong'}"
try old-profile installed "del p['fileManager'], p['desktop']; p['taskbar']['pinned'][0] = 'org.kde.dolphin'"
try dutch installed "p['locale'].update(language='nl_NL', keyboard='us:intl')"
try latest installed "p['kernel'] = 'latest'"
try realtime installed "p['kernel'] = 'realtime'"
