#!/usr/bin/env bash
# Evaluate every system with the settings that change the most. Builds nothing; takes minutes.
#   scripts/check-systems.sh            all of them
#   scripts/check-systems.sh zen small  only these names
set -euo pipefail
cd "$(dirname "$0")/.."
nix=(nix --extra-experimental-features "nix-command flakes")
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

only=" $* "
wanted() { [ "$only" = "  " ] || [[ "$only" == *" $1 "* ]]; }

try() { # name, system, changes to profile.json as Python
  wanted "$1" || return 0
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

# What lib/compat.nix says of packages that NixOS cannot make: the builder's advice depends on these words.
if wanted compatibility; then
  dir="$work/compatibility"
  mkdir "$dir"
  cp -r flake.nix flake.lock profile.json lib modules hosts pkgs tests patches payload branding tools scripts "$dir/"
  jq '.packages = ["htop", "no-such-package", "python3Packages", "reaper", "neofetch"] | .windows.manager = "lutris" | .hardware.extraDrivers = ["r8125"] | .boot.entries = [{name: "Zen", kernel: "zen"}]' profile.json >"$dir/profile.json"
  got=$("${nix[@]}" eval --json "path:$dir#compatibility" 2>/dev/null | jq -r '"\(.packages | [.htop, ."no-such-package", .python3Packages, .reaper, .neofetch, .lutris, .ardour] | map(.state) | join(" ")) / \(.drivers | map(.r8125) | join(" "))"')
  [ "$got" = "ok missing notPackage unfree removed unfree ok / ok ok" ] || { echo "FAILED  compatibility: $got"; exit 1; }
  echo "ok      compatibility: $got"
fi

kde="p['desktop'] = 'plasma'; "
light="p['desktop'] = 'xfce'; "

# Which file manager a system really gets: the default program for folders, the parts that come
# with rustyfiles, and the first pin of the taskbar.
files() { # name, changes to profile.json as Python, what is wanted
  wanted "$1" || return 0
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
files xfce "$light" "com.rustyfiles.linux.desktop program=1 keys=1 pin=com.rustyfiles.linux"
files xfce-thunar "$light p['fileManager'] = 'nautilus'" "thunar.desktop program=0 keys=0 pin=thunar"
files dolphin "$kde p['fileManager'] = 'dolphin'" "org.kde.dolphin.desktop program=0 keys=0 pin=org.kde.dolphin"
# TwinDesk: the program, its source for the installer, its ports, and who may run its input helper.
twindesk() { # name, system, changes to profile.json as Python, what is wanted
  wanted "$1" || return 0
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
# Smooth: the program, its source for the installer, its session, and that the usual desktop stays the first one.
smooth() { # name, system, changes to profile.json as Python, what is wanted
  wanted "$1" || return 0
  try "$1" "$2" "$3"
  local got
  got=$("${nix[@]}" eval --raw "path:$work/$1#nixosConfigurations.$2.config" --apply 'c:
    let
      on = b: if b then "1" else "0";
      names = map (p: p.pname or p.name) c.environment.systemPackages;
      display = c.services.displayManager;
    in
    "program=${on (builtins.elem "smooth" names)} source=${on ((c.environment.etc."nixdaw/inputs".source.entries or { }) ? smooth)} session=${on (builtins.elem "smooth" display.sessionData.sessionNames)} first=${toString display.defaultSession}"' 2>/dev/null)
  [ "$got" = "$4" ] || { echo "FAILED  $1: $got"; return 1; }
  echo "ok      $1: $got"
}
smooth no-smooth iso "pass" "program=0 source=0 session=0 first="
smooth smooth iso "p['smooth'] = True" "program=1 source=1 session=1 first="
smooth smooth-installed installed "p['smooth'] = True" "program=1 source=0 session=1 first="
smooth smooth-plasma iso "$kde p['smooth'] = True" "program=1 source=1 session=1 first=plasma"
smooth smooth-xfce installed "$light p['smooth'] = True; p['theme']['mode'] = 'light'" "program=1 source=0 session=1 first=xfce"
try live iso "pass"
try test iso-test "pass"
try installed installed "pass"
try plasma-installed installed "$kde"
try xfce-installed installed "$light"

# The desktop, and the MacOSStyle theme on it: the themes and extensions a new user starts with.
desktop() { # name, changes to profile.json as Python, what is wanted
  wanted "$1" || return 0
  try "$1" iso "$2"
  local got
  got=$("${nix[@]}" eval --raw "path:$work/$1#nixosConfigurations.iso.config" --apply 'c:
    let
      on = b: if b then "1" else "0";
      look = c.daw.dconf."org/gnome/desktop/interface";
      extensions = map (e: builtins.head (builtins.split "@" e)) c.daw.dconf."org/gnome/shell".enabled-extensions;
    in
    "gnome=${on c.services.desktopManager.gnome.enable} plasma=${on c.services.desktopManager.plasma6.enable}"
    + (if c.services.xserver.desktopManager.xfce.enable then " xfce=1 ${c.daw.xfconf.xsettings.Net.ThemeName} ${c.services.displayManager.defaultSession}" else "")
    + (if c.services.desktopManager.gnome.enable then
      " ${look.gtk-theme} ${look.icon-theme} ${look.cursor-theme} ${builtins.concatStringsSep "," extensions}"
    else "")')
  [ "$got" = "$3" ] || { echo "FAILED  $1: $got"; return 1; }
  echo "ok      $1: $got"
}
desktop gnome "pass" "gnome=1 plasma=0 adw-gtk3-dark daw-os-glass-dark breeze_cursors dash-to-dock,appindicatorsupport"
desktop kde "$kde" "gnome=0 plasma=1"
desktop xfce-light "$light p['theme']['mode'] = 'light'" "gnome=0 plasma=0 xfce=1 adw-gtk3 xfce"
desktop whitesur "p['theme']['macStyle'] = 'whitesur'" "gnome=1 plasma=0 WhiteSur-Dark MacTahoe-dark MacTahoe-cursors dash-to-dock,appindicatorsupport,user-theme,blur-my-shell"
desktop tahoe "p['theme'].update(macStyle='tahoe', mode='light')" "gnome=1 plasma=0 MacTahoe-Light MacTahoe-light MacTahoe-cursors dash-to-dock,appindicatorsupport,user-theme,blur-my-shell"
for style in whitesur tahoe; do
  wanted "kde-$style" || continue
  if try "kde-$style" iso "$kde p['theme']['macStyle'] = '$style'" >"$work/refused"; then
    echo "FAILED  $style was built without GNOME"
    exit 1
  fi
  grep -q "made for GNOME" "$work/refused" || { cat "$work/refused"; exit 1; }
  echo "ok      $style on KDE Plasma is refused"
done
# Combinations that stopped the build until docs/incompatability-settings-table.md was made.
recipe() { echo "import os; p['customModule'] = 'custom.nix'; open(os.path.join(os.path.dirname(path), 'payload/custom.nix'), 'w').write('{ config, lib, pkgs, ... }:\n{\n' + '\n'.join(next(r['lines'] for r in json.load(open('lib/recipes.json')) if r['id'] == '$1')) + '\n}\n')"; }
try empty-taskbar iso "p['taskbar']['pinned'] = []"
# VST folders: Linux plug-ins are programs of the system, Windows ones are for nixdaw-plugins. The files are not needed for this.
vst="p['pluginFolders'] = [dict(name=n, file=n, sha256=d * 64, linux=l, windows=w) for n, d, l, w in (('Linux', '1', 2, 0), ('Windows', '2', 0, 2), ('Both', '3', 1, 1))]"
folders() { # name, system, changes to profile.json as Python, what is wanted
  wanted "$1" || return 0
  try "$1" "$2" "$3"
  local got
  got=$("${nix[@]}" eval --raw "path:$work/$1#nixosConfigurations.$2.config" --apply 'c:
    let on = b: if b then "1" else "0"; in
    "linux=${toString (builtins.length (builtins.filter (p: builtins.match "daw-os-vst-.*" (p.name or "") != null) c.environment.systemPackages))} windows=${on (c.environment.etc ? "nixdaw/plugins")} start=${on (c.environment.etc ? "xdg/autostart/nixdaw-first-start.desktop")}"')
  [ "$got" = "$4" ] || { echo "FAILED  $1: $got"; return 1; }
  echo "ok      $1: $got"
}
folders vst iso "$vst" "linux=2 windows=1 start=1"
folders vst-installed installed "$vst" "linux=2 windows=1 start=1"
folders vst-no-wine iso "$vst; p['windows']['enable'] = False" "linux=2 windows=0 start=0"
try niri-plasma iso "$kde$(recipe niri)"
try ssh-iso iso "$(recipe ssh)"
try jack2 iso "p['audio']['server'] = 'jack2'"
try automatic installed "p['tuning'].update(power='automatic')"
try plain iso "p['windows']['enable'] = False; p['tuning'].update(power='automatic', dawMode=False); p['tray']['latencyChecker'] = False"
colours="['1e1e2e','181825','313244','45475a','585b70','cdd6f4','f5e0dc','b4befe','f38ba8','fab387','f9e2af','a6e3a1','94e2d5','89b4fa','cba6f7','f2cdcd']"
try plasma-theme iso "$kde p['theme'] = {'mode': 'dark', 'accent': '#89B4FA', 'colors': $colours}"
try xfce-theme installed "$light p['theme'] = {'mode': 'dark', 'accent': '#89B4FA', 'colors': $colours, 'panelPosition': 'top', 'panelFloating': True, 'terminalOpacity': 80}"
try theme iso "p['theme'] = {'mode': 'dark', 'accent': '#89B4FA', 'colors': $colours, 'font': 'Figtree', 'panelSize': 'large'}; p['icons'] = {'set': 'daw-os'}"
# The glass effect: which window effect and Plasma style a system starts with.
glass() { # name, changes to profile.json as Python, what is wanted
  wanted "$1" || return 0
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
try zen iso "p['kernel'] = 'zen'"
try zen-installed installed "p['kernel'] = 'zen'"

# The settings about starting, disk space and extra ways to get programs: what reaches the system.
if wanted small; then
  try small iso "p['boot'] = dict(timeout=5, memtest=False, splash=False, messages=True); p['iso'] = dict(compression='balanced', manuals=False, rescueTools=False); p['storage'] = dict(filesystems=['exfat', 'ntfs']); p['extras'] = dict(flatpak=True, appimage=True); p['locale']['formats'] = 'nl_NL'; p['audio'].update(minQuantum=64, maxQuantum=1024); p['branding'].update(menuPrefix='Start', edition='Studio Pro')"
  got=$("${nix[@]}" eval --raw "path:$work/small#nixosConfigurations.iso.config" --apply 'c:
    let
      on = b: if b then "1" else "0";
      fs = c.boot.supportedFilesystems;
      clock = c.services.pipewire.extraConfig.pipewire."92-nixdaw-latency"."context.properties";
    in
    "menu=${toString c.boot.loader.timeout} memtest=${on c.boot.loader.grub.memtest86.enable} picture=${on c.boot.plymouth.enable} messages=${toString c.boot.consoleLogLevel}"
    + " packed=${c.isoImage.squashfsCompression} manuals=${on (c.documentation.enable || c.documentation.man.man-db.enable)} tools=${toString (builtins.length c.environment.defaultPackages)}"
    + " zfs=${on fs.zfs} xfs=${on fs.xfs} ntfs=${on fs.ntfs} exfat=${on fs.exfat} btrfs=${on fs.btrfs}"
    + " flatpak=${on c.services.flatpak.enable} appimage=${on c.programs.appimage.binfmt} dates=${c.i18n.extraLocaleSettings.LC_TIME}"
    + " buffers=${toString clock."default.clock.min-quantum"}-${toString clock."default.clock.max-quantum"} title=${c.isoImage.prependToMenuLabel}| ${c.system.nixos.variant_id}"')
  expected="menu=5 memtest=0 picture=0 messages=7 packed=zstd -Xcompression-level 12 manuals=0 tools=1 zfs=0 xfs=0 ntfs=1 exfat=1 btrfs=1 flatpak=1 appimage=1 dates=nl_NL.UTF-8 buffers=64-1024 title=Start | studio-pro"
  [ "$got" = "$expected" ] || { echo "FAILED  small: $got"; exit 1; }
  echo "ok      small: $got"
fi
try small-installed installed "p['boot'] = dict(splash=False, messages=True); p['extras'] = dict(flatpak=True, appimage=True); p['locale']['formats'] = 'nl_NL'"
try uncompressed iso "p['iso']['compression'] = 'none'; p['boot'] = dict(splashTheme='spinner')"

own="p['customModule'] = 'custom.nix'; open(path.replace('profile.json', 'payload/custom.nix'), 'w').write('{ pkgs, ... }: { environment.systemPackages = [ pkgs.htop ]; }')"
try own iso "$own"
try own-installed installed "$own"

# The settings for sound: what reaches the files of PipeWire, WirePlumber and the kernel.
if wanted sound; then
  try sound iso "p['audio'].update(allowedRates=[48000, 96000], resampleQuality=10, jackByDefault=True, modules=['noiseRemoval', 'virtualCable', 'equalizer', 'network'], systemCheck=True); p['soundCard'] = dict(match='alsa_card.usb-X.1', name='Studio', headroom=256, periodSize=512, periods=4, neverSleep=True, proAudio=True, irqMode=True, disableBatch=True, rate=48000, format='S32LE', implicitFeedback=True)"
  got=$("${nix[@]}" eval --raw "path:$work/sound#nixosConfigurations.iso.config" --apply 'c:
    let
      rules = c.services.pipewire.wireplumber.extraConfig."51-daw-os-sound-card"."monitor.alsa.rules";
      pw = c.services.pipewire.extraConfig;
      has = name: if builtins.any (p: (p.pname or p.name) == name) c.environment.systemPackages then "1" else "0";
    in
    builtins.toJSON (map (r: [ r.matches r.actions.update-props ]) rules)
    + " rates=${toString pw.pipewire."92-nixdaw-latency"."context.properties"."default.clock.allowed-rates"} quality=${toString pw.client."92-daw-os-resample"."stream.properties"."resample.quality"}"
    + " parts=${toString (builtins.filter (n: builtins.match "93-.*" n != null) (builtins.attrNames pw.pipewire))} ports=${toString c.networking.firewall.allowedUDPPorts}"
    + " easyeffects=${has "easyeffects"} rtcqs=${has "rtcqs"} jack=${has "daw-os-jack-entries"} usb=${if builtins.match ".*implicit_fb=1,1.*" (builtins.replaceStrings [ "\n" ] [ " " ] c.boot.extraModprobeConfig) != null then "1" else "0"}"')
  expected='[[[{"device.name":"~^alsa_card[.].*usb-X\\.1"}],{"device.description":"Studio","device.profile":"pro-audio"}],[[{"node.name":"~^alsa_(input|output)[.].*usb-X\\.1"}],{"api.alsa.disable-batch":true,"api.alsa.disable-tsched":true,"api.alsa.headroom":256,"api.alsa.period-num":4,"api.alsa.period-size":512,"audio.format":"S32LE","audio.rate":48000,"session.suspend-timeout-seconds":0}]] rates=48000 96000 quality=10 parts=93-daw-os-network 93-daw-os-noise-removal 93-daw-os-virtual-cable'
  [[ "$got" == "$expected"* && "$got" == *"easyeffects=1 rtcqs=1 jack=1 usb=1" && "$got" == *" ports="*9875* ]] || { echo "FAILED  sound: $got"; exit 1; }
  echo "ok      sound"
fi
try sound-jack2 installed "p['audio'].update(server='jack2', jackPeriods=3, jackDesktopSound=True, modules=['equalizer', 'network']); p['soundCard'] = dict(headroom=64, implicitFeedback=True)"
# Graphics and devices: NVIDIA's driver in one entry or in the first one, and all the rest at once.
if wanted devices; then
  everything="p['hardware'] = dict(mesa=['opencl', 'tools'], videoAcceleration=True, bluetooth=False, devices=['streamdeck', 'tablet'], extraDrivers=list(json.load(open(path.replace('profile.json', 'lib/drivers.json'))))); p['tuning'].update(power='automatic', laptop=True, smt=False, wifiAwake=True); p['kernelSettings'] = dict(blockModules=['pcspkr']); p['memory'] = dict(zram=True); p.setdefault('storage', {})['scheduler'] = 'bfq'"
  try devices iso "$everything"
  try devices-installed installed "$everything"
  try devices-xfce iso "$light $everything"
  got=$("${nix[@]}" eval --raw "path:$work/devices#nixosConfigurations.iso.config" --apply 'c:
    let
      on = b: if b then "1" else "0";
      blocked = c.boot.blacklistedKernelModules;
    in
    "bluetooth=${on c.hardware.bluetooth.enable} smt=${on (!builtins.elem "nosmt" c.boot.kernelParams)} tlp=${on c.services.tlp.enable} other=${on c.services.power-profiles-daemon.enable}"
    + " wifi=${toString c.networking.networkmanager.wifi.powersave} zram=${on c.zramSwap.enable} disks=${c.hardware.block.defaultSchedulerRotational}"
    + " blocked=${on (builtins.all (n: builtins.elem n blocked) [ "pcspkr" "btusb" "r8169" "rtw88_8822bu" ])} deck=${on c.programs.streamdeck-ui.enable} tablet=${on c.hardware.opentabletdriver.enable}"')
  expected="bluetooth=0 smt=0 tlp=1 other=0 wifi= zram=1 disks=bfq blocked=1 deck=1 tablet=1"
  [ "$got" = "$expected" ] || { echo "FAILED  devices: $got"; exit 1; }
  echo "ok      devices: $got"
fi
if wanted nvidia; then
  try nvidia iso "p['unfree'] = True; p['hardware'] = dict(graphics='nvidia', videoAcceleration=True); p['boot'] = dict(entries=[dict(name='GTX 10', graphics='nvidia-580'), dict(name='GTX 700', graphics='nvidia-470'), dict(name='Zen', kernel='zen')])"
  try nvidia-entry iso "p['unfree'] = True; p['boot'] = dict(entries=[dict(name='NVIDIA', graphics='nvidia')])"
  try nvidia-installed installed "p['unfree'] = True; p['hardware'] = dict(graphics='nvidia')"
  graphics='c:
    let show = s: "${toString s.services.xserver.videoDrivers}:${if s.hardware.nvidia.enabled then builtins.head (builtins.split "[.]" s.hardware.nvidia.package.version) else "-"}";
    in builtins.concatStringsSep " / " ([ (show c) ] ++ map (e: show e.configuration) (builtins.attrValues c.specialisation))'
  for check in "nvidia iso|nvidia:620 / nvidia:580 / nvidia:470 / nvidia:620 / modesetting fbdev:-" "nvidia-entry iso|modesetting fbdev:- / nvidia:620" \
    "nvidia-installed installed|nvidia:620 / modesetting fbdev:-"; do
    read -r name system <<<"${check%%|*}"
    got=$("${nix[@]}" eval --raw "path:$work/$name#nixosConfigurations.$system.config" --apply "$graphics")
    [ "$got" = "${check#*|}" ] || { echo "FAILED  $name: $got"; exit 1; }
    echo "ok      $name: $got"
  done
fi
# The choices about the desktop, language, browser, network and Wine, with everything on.
more="p['windows'].update(scale=200, wine='staging', asio=False, manager='bottles'); p['locale'].update(more=['nl_NL', 'de_DE'], keyboardOptions=['caps:escape', 'compose:ralt'], inputMethod=['chinese', 'japanese', 'korean']); p['desktopSettings'] = dict(nightLight=True, windowButtons='left', screenScale=200); p['defaultApps'] = dict(web='firefox'); p['fonts'] = dict(extra=['cjk', 'world']); p['browser'] = dict(homepage='https://example.org/', languages=['nl'], noTelemetry=True); p['network'] = dict(openPorts=['udp:9000', 'tcp:8000-8010']); p['extras'] = dict(printing=True); p['desktopRemove'] = sum((list(d) for d in json.load(open(path.replace('profile.json', 'lib/desktop-programs.json'))).values()), [])"
try choices iso "$more"
try choices-plasma installed "$kde $more"
try choices-xfce iso "$light $more"
if wanted choices; then
  got=$("${nix[@]}" eval --raw "path:$work/choices#nixosConfigurations.iso.config" --apply 'c:
    let has = name: if builtins.any (p: (p.pname or p.name) == name) c.environment.systemPackages then "1" else "0"; in
    "ports=${builtins.toJSON c.networking.firewall.allowedUDPPortRanges}${builtins.toJSON c.networking.firewall.allowedTCPPortRanges} calculator=${has "gnome-calculator"} monitor=${has "gnome-system-monitor"} bottles=${has "bottles"} asio=${has "wineasio"} cups=${if c.services.printing.enable then "1" else "0"} web=${toString c.xdg.mime.defaultApplications."x-scheme-handler/https"} keys=${c.services.xserver.xkb.options} staging=${toString (builtins.length (builtins.filter (p: builtins.match ".*staging.*" (p.name or "") != null) c.environment.systemPackages))}"')
  expected='ports=[{"from":9000,"to":9000}][{"from":8000,"to":8010}] calculator=0 monitor=1 bottles=1 asio=0 cups=1 web=firefox.desktop keys=caps:escape,compose:ralt staging=1'
  [ "$got" = "$expected" ] || { echo "FAILED  choices: $got"; exit 1; }
fi
# Every name in the ready-made choices of music software.
try bundles iso "
for b in json.load(open(path.replace('profile.json', 'lib/bundles.json'))).values():
    for part, names in ((p['audio']['daws'], b['daws']), (p['audio']['plugins'], b['plugins']), (p['packages'], b['packages'])):
        part.extend(n for n in names if n not in part)"

disk="p['install'] = dict(encrypt='yes', swap=8, snapshots=True, bootLoader='limine', secureBoot=True, autoLogin=True, autoUpdate='weekly')"
try install installed "$disk"
try install-plasma installed "$kde $disk"
try install-xfce installed "$light $disk"
try install-ext4 installed "p['install'] = dict(layout='ext4', besideWindows='no')"
if wanted install; then
  got=$("${nix[@]}" eval --raw "path:$work/install#nixosConfigurations.installed.config" --apply 'c:
    let yes = v: if v then "1" else "0"; in
    "limine=${yes c.boot.loader.limine.enable} systemd=${yes c.boot.loader.systemd-boot.enable} secure=${yes c.boot.loader.limine.secureBoot.enable} snapshots=${toString (builtins.attrNames c.services.snapper.configs)} user=${toString c.services.displayManager.autoLogin.user} update=${c.systemd.timers.daw-os-update.timerConfig.OnCalendar}"')
  [ "$got" = "limine=1 systemd=0 secure=1 snapshots=home user=studio update=weekly" ] || { echo "FAILED  install: $got"; exit 1; }
  echo "ok      install: $got"
fi

entries="p['boot'] = dict(textMenu=True, entries=[dict(name='Zen kernel', kernel='zen'), dict(name='Newest', kernel='latest'), dict(name='Safe graphics', parameters=['nomodeset'])])"
try entries iso "$entries"
try entries-zen iso "p['kernel'] = 'zen'; p['boot'] = dict(entries=[dict(name='Standard', kernel='default')])"
if wanted entries; then
  got=$("${nix[@]}" eval --raw "path:$work/entries#nixosConfigurations.iso.config" --apply 'c:
    builtins.concatStringsSep "; " (map (s: "${s.configuration.isoImage.configurationName}=${if builtins.elem "nomodeset" s.configuration.boot.kernelParams then "nomodeset " else ""}${s.configuration.boot.kernelPackages.kernel.version} zfs=${if s.configuration.boot.supportedFilesystems.zfs then "1" else "0"}") (builtins.attrValues c.specialisation))')
  [[ "$got" =~ ^"Zen kernel="[0-9.]+" zfs=0; Newest="[0-9.]+" zfs=0; Safe graphics=nomodeset "[0-9.]+" zfs=1"$ ]] || { echo "FAILED  entries: $got"; exit 1; }
  echo "ok      entries: $got"
fi

# A stick that keeps files, and the disks that start without an installation.
try keep iso "p['live'] = dict(persistence=True); p['iso'] = dict(vmTools=False)"
if wanted keep; then
  got=$("${nix[@]}" eval --raw "path:$work/keep#nixosConfigurations.iso.config" --apply 'c: "${toString (builtins.attrNames c.fileSystems)}"')
  [ "$got" = "/ /home /iso /nix/.ro-store /nix/.rw-store /nix/store" ] || { echo "FAILED  keep: $got"; exit 1; }
fi
images() { # name, changes to profile.json as Python
  wanted "$1" || return 0
  try "$1" image "$2"
  local kind
  for kind in raw-efi hyperv virtualbox; do
    "${nix[@]}" eval --raw "path:$work/$1#packages.x86_64-linux.image-$kind.drvPath" >/dev/null 2>"$work/log" || { echo "FAILED  $1 $kind"; tail -20 "$work/log"; return 1; }
    local mounts want="/ /boot"
    [ "$kind" != virtualbox ] || want="/"
    mounts=$("${nix[@]}" eval --raw "path:$work/$1#nixosConfigurations.image.config.system.build.images.$kind.passthru.config.fileSystems" --apply 'f: toString (builtins.attrNames f)' 2>/dev/null)
    [ "$mounts" = "$want" ] || { echo "FAILED  $1 $kind: $mounts"; return 1; }
    echo "ok      $1 $kind"
  done
}
images image "$disk"
images image-xfce "$light"

# Every recipe for custom.nix on its own.
if wanted recipes; then
  try recipes installed "p['unfree'] = True"
  count=$(python3 -c 'import json; print(len(json.load(open("lib/recipes.json"))))')
  for ((from = 0; from < count; from += 7)); do
    got=$("${nix[@]}" eval --impure --json --expr "import ./tests/recipes.nix { dir = \"$work/recipes\"; from = $from; to = $((from + 7)); }")
    [ "$got" = "[]" ] || { echo "FAILED  recipes: $got"; exit 1; }
  done
  echo "ok      recipes: all $count"
fi

# lib/profile.nix and tools/studio/rules.py each have a list of defaults. They must be the same.
if wanted defaults; then
  echo '{}' >"$work/empty.json"
  "${nix[@]}" eval --json --impure --expr "import $PWD/lib/profile.nix { lib = (builtins.getFlake \"path:$PWD\").inputs.nixpkgs.lib; file = $work/empty.json; }" >"$work/defaults.json"
  python3 - "$work/defaults.json" <<'PY'
import json, sys
sys.path.insert(0, "tools/studio")
import rules
nix, page = (dict(rules.flatten(p)) for p in (json.load(open(sys.argv[1])), rules.DEFAULTS))
wrong = [f"{k}: {nix.get(k)!r} in lib/profile.nix, {page.get(k)!r} in rules.py" for k in sorted({*nix, *page}) if nix.get(k) != page.get(k)]
sys.exit("FAILED  defaults\n" + "\n".join(wrong) if wrong else 0)
PY
  echo "ok      defaults: lib/profile.nix and rules.py agree"
fi
