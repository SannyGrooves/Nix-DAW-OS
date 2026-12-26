#!/usr/bin/env bash
# Install or update ISO DAW Builder on Linux, or inside WSL on Windows.
#   install.sh [--target FOLDER] [--yes] [--older]
# Run it again to update: your settings, pictures, programs and history stay. It asks before it puts
# an older version over a newer one; with --yes it stops there, unless you add --older.
set -euo pipefail

target="$HOME/iso-daw-builder"
yes=false
older=false
while [ $# -gt 0 ]; do
  case "$1" in
    --target) target=${2%/}; shift 2 ;;
    --yes) yes=true; shift ;;
    --older) older=true; shift ;;
    --source) source_dir=$2; shift 2 ;;
    *) echo "unknown option: $1" >&2; exit 2 ;;
  esac
done
source_dir=${source_dir:-$(cd "$(dirname "$0")/../.." && pwd)}

say() { printf '%s\n' "$*"; }
stop() { printf 'Stopped: %s\n' "$*" >&2; exit 1; }
agree() {
  $yes && return 0
  local answer
  read -r -p "$1 [y/N] " answer </dev/tty || return 1
  [[ $answer == [yYjJ]* ]]
}

[ "$(uname -m)" = x86_64 ] || stop "this needs a 64-bit Intel or AMD computer."
[ -f "$source_dir/flake.nix" ] && [ -f "$source_dir/tools/studio/studio.py" ] || stop "$source_dir does not hold the builder."
case "$target" in
  /mnt/[a-z]/*) stop "choose a folder in the Linux file system, such as ~/iso-daw-builder. Under /mnt a build is slow and fails." ;;
esac
[ "$(id -u)" != 0 ] || [ -n "${IDB_ALLOW_ROOT:-}" ] || stop "run this as your own user, not as root."

# An old download is easily started again by mistake. Its ISOs lack everything that came later.
have=$(cat "$target/VERSION" 2>/dev/null || true)
new=$(cat "$source_dir/VERSION" 2>/dev/null || true)
have=${have%$'\r'} new=${new%$'\r'}
if [ -f "$target/tools/studio/studio.py" ] && [ -n "$have" ] && [ -n "$new" ] && [ "$have" != "$new" ] \
  && [ "$(printf '%s\n%s\n' "$have" "$new" | sort -V | tail -1)" = "$have" ] && ! $older; then
  say "Version $have is installed. This is the older version $new, which lacks what came later."
  say "The newest version is one command away: ~/.local/bin/iso-daw-builder --update"
  ! $yes || stop "nothing was changed. Add --older to install $new anyway."
  agree "Replace $have by the older $new?" || stop "nothing was changed."
fi

# A build that is running reads the files that would be replaced.
if [ -f "$target/installer/linux/start.sh" ] && bash "$target/installer/linux/start.sh" --address >/dev/null 2>&1; then
  stop "the builder is running. Close its window first, or press Ctrl+C in it. Nothing was changed."
fi

# 1. Tools
missing=()
for tool in git python3 curl xz; do
  command -v "$tool" >/dev/null || missing+=("$tool")
done
if [ ${#missing[@]} -gt 0 ]; then
  command -v apt-get >/dev/null || stop "install these first: ${missing[*]}"
  agree "These tools are missing: ${missing[*]}. Install them with apt?" || stop "nothing was changed."
  sudo apt-get update
  sudo apt-get install -y git python3 curl xz-utils
fi
python3 -c 'import sys; sys.exit(sys.version_info < (3, 10))' || stop "Python 3.10 or newer is needed (Ubuntu 22.04 or newer has it)."

# 2. Nix
profile=/nix/var/nix/profiles/default/etc/profile.d/nix-daemon.sh
single="$HOME/.nix-profile/etc/profile.d/nix.sh"
for file in "$profile" "$single"; do
  if ! command -v nix >/dev/null && [ -f "$file" ]; then
    set +u; . "$file"; set -u
  fi
done
if ! command -v nix >/dev/null; then
  say "Nix builds the ISO. Its official installer from nixos.org makes a folder /nix and needs your password."
  agree "Download and install Nix now?" || stop "nothing was changed."
  script=$(mktemp)
  curl --proto '=https' --tlsv1.2 -fsSL https://nixos.org/nix/install -o "$script"
  if [ -d /run/systemd/system ]; then
    sh "$script" --daemon --yes
  else
    # Without systemd (an older WSL setting) there is nothing to run the Nix service.
    sh "$script" --no-daemon --yes
  fi
  rm -f "$script"
fi

# 3. The project
mine=(profile.json payload branding profiles)
newer_lock() { # the lock with the newest packages wins
  python3 - "$1" "$2" <<'PY'
import json, sys
def date(path):
    try:
        lock = json.load(open(path))
        return lock["nodes"][lock["nodes"][lock["root"]]["inputs"]["nixpkgs"]]["locked"].get("lastModified", 0)
    except (OSError, ValueError, KeyError):
        return -1
sys.exit(0 if date(sys.argv[1]) > date(sys.argv[2]) else 1)
PY
}
commit() {
  git -C "$target" add -A
  git -C "$target" -c user.name="ISO DAW Builder" -c user.email=builder@localhost commit -q --allow-empty -m "$1"
}

# The builder keeps copies of the settings outside its folder, for when that folder is emptied.
copies="$HOME/.local/share/iso-daw-builder/settings"
from_copy() { # to this file, when there is a copy and you want it
  local copy
  [ "$target" = "$HOME/iso-daw-builder" ] || return 1
  copy=$(ls -1 "$copies"/*.json 2>/dev/null | tail -1) || true
  [ -n "$copy" ] && python3 -m json.tool "$copy" >/dev/null 2>&1 || return 1
  agree "Your settings are gone, but there is a copy of $(basename "$copy" .json). Use it?" || return 1
  cp "$copy" "$1"
  local place; place=$(dirname "$1")
  if [ -f "$copies/custom.nix" ] && [ ! -e "$place/payload/custom.nix" ]; then
    mkdir -p "$place/payload" && cp "$copies/custom.nix" "$place/payload/custom.nix"
  fi
  [ ! -d "$copies/profiles" ] || [ -e "$place/profiles" ] || cp -r "$copies/profiles" "$place/profiles"
  say "The copy of your settings is used. Added programs, plug-ins and pictures are not in it: when the builder says that one is missing, add it again."
}

# First a complete copy next to the target, so that a failure here leaves the old builder whole.
mkdir -p "$(dirname "$target")"
# Your own files wait in a folder next to it, so that moving them is one step each and copies no
# gigabytes of plug-ins. Whatever stops the installer, they are put back or stay there; never deleted.
put_back() {
  local item
  for item in "$1"/*; do
    [ -e "$item" ] || continue
    mkdir -p "$target"
    rm -rf "${target:?}/$(basename "$item")"
    mv "$item" "$target/"
  done
  rmdir "$1"
}
for earlier in "$target".kept.*; do # an installation that was cut off
  [ ! -d "$earlier" ] || put_back "$earlier"
done
kept=$(mktemp -d "$target.kept.XXXXXX")
fresh=$(mktemp -d "$target.new.XXXXXX")
replaced="" # the commit to go back to, while the program itself is being replaced
finish() {
  local status=$?
  set +e
  rm -rf "$fresh" "$fresh.found"
  [ ! -d "$kept" ] || put_back "$kept"
  if [ -n "$replaced" ]; then
    git -C "$target" add -A
    git -C "$target" reset -q --hard "$replaced" && say "The update did not finish. The builder and your files are as they were before it." >&2
  fi
  exit $status
}
trap finish EXIT
(cd "$source_dir" && tar -cf - --exclude=./.git --exclude=./.studio --exclude='./result*' --exclude=./dist \
  --exclude=./test-output --exclude=__pycache__ .) | tar -xf - -C "$fresh" --no-same-owner --no-same-permissions

# A folder without a working builder: an installation or removal that stopped halfway, or something
# else. It gets another name, so nothing in it is lost, and the settings are taken from it.
if [ -d "$target" ] && [ ! -f "$target/tools/studio/studio.py" ]; then
  if [ -z "$(ls -A "$target")" ]; then
    rmdir "$target"
  else
    [ "$target" = "$HOME/iso-daw-builder" ] || stop "$target exists and is something else. Choose another folder with --target."
    old="$target-old-$(date +%Y%m%d-%H%M%S)"
    mv "$target" "$old"
    say "There was a folder $target without a working builder in it. It is now $old."
    before=$(git --git-dir="$old/.git" log -1 --format=%H --grep='^Before the update' --grep='^ISO DAW Builder' 2>/dev/null) || before=""
    if [ -n "$before" ]; then
      for item in "${mine[@]}"; do
        git --git-dir="$old/.git" archive "$before" "$item" 2>/dev/null | tar -xf - -C "$kept" 2>/dev/null || true
      done
    fi
    if [ -n "$before" ] || [ -f "$old/VERSION" ]; then
      for item in "${mine[@]}"; do # what is still in the folder is newer than what git has
        [ ! -e "$old/$item" ] || cp -a "$old/$item" "$kept/" || say "Note: $old/$item could not be read completely."
      done
      if [ -d "$old/.studio/history" ]; then
        mkdir -p "$fresh/.studio"
        cp -a "$old/.studio/history" "$fresh/.studio/" || say "Note: the history could not be read completely."
      fi
    fi
    if [ -f "$kept/profile.json" ]; then
      if python3 -m json.tool "$kept/profile.json" >/dev/null 2>&1; then
        say "Your settings were found in it and are used again."
      else
        rm -f "$kept/profile.json"
      fi
    fi
  fi
fi
if [ -e "$target" ]; then
  [ -d "$target" ] || stop "$target exists and is not a folder. Choose another folder with --target."
  [ "$(cd "$target" && pwd -P)" != "$(cd "$source_dir" && pwd -P)" ] || stop "that is the folder this installer runs from."
  say "Updating $target. Your settings, pictures, programs and history stay."
  [ -d "$target/.git" ] || git -C "$target" init -q
  # The settings are gone, for example after a removal that stopped halfway. Git still has them.
  if [ ! -f "$target/profile.json" ]; then
    last=$(git -C "$target" log -1 --format=%H --diff-filter=AM -- profile.json 2>/dev/null) || last=""
    for place in "" ${last:+"$last"}; do # first what the last export added, then the last commit
      if git -C "$target" show "$place:./profile.json" >"$fresh.found" 2>/dev/null && python3 -m json.tool "$fresh.found" >/dev/null 2>&1; then
        mv "$fresh.found" "$target/profile.json"
        break
      fi
    done
    rm -f "$fresh.found"
    if [ -f "$target/profile.json" ]; then
      say "The file with your settings was missing. The last one was found in the history and is used again."
    elif ! from_copy "$target/profile.json"; then
      say "Note: the file with your settings, profile.json, is missing. The standard settings are used."
    fi
  fi
  if [ "$target" = "$HOME/iso-daw-builder" ] && [ -f "$target/profile.json" ]; then
    mkdir -p "$copies" && cp "$target/profile.json" "$copies/$(date +%F).json" || say "Note: no copy of your settings could be made."
  fi
  commit "Before the update of $(date +%F)" # everything can be found back in git
  replaced=$(git -C "$target" rev-parse HEAD)
  for item in "${mine[@]}"; do
    [ ! -e "$target/$item" ] || mv "$target/$item" "$kept/"
  done
  ! newer_lock "$target/flake.lock" "$source_dir/flake.lock" || cp "$target/flake.lock" "$kept/"
  # Files of the earlier version that the new one no longer has must go.
  git -C "$target" ls-files -z | (cd "$target" && xargs -0 rm -f --)
else
  # What an earlier removal kept. The newest, when there are more.
  saved=$(ls -1dt "$target-settings" "$target-settings-"* 2>/dev/null | head -1) || true
  if [ -z "$(ls -A "$kept")" ] && [ -n "$saved" ] && python3 -m json.tool "$saved/profile.json" >/dev/null 2>&1 \
    && agree "Your settings of an earlier installation are in $saved. Use them again?"; then
    for item in "${mine[@]}"; do
      [ ! -e "$saved/$item" ] || cp -a "$saved/$item" "$kept/"
    done
    ! newer_lock "$saved/flake.lock" "$source_dir/flake.lock" || cp "$saved/flake.lock" "$kept/"
    if [ -d "$saved/.studio/history" ]; then
      mkdir -p "$fresh/.studio"
      cp -a "$saved/.studio/history" "$fresh/.studio/"
    fi
    say "Your settings from $saved are used again. That folder stays as it is."
  elif [ ! -f "$kept/profile.json" ]; then
    from_copy "$kept/profile.json" || true
  fi
  say "Installing in $target."
  mkdir -p "$target"
  git -C "$target" init -q
fi
cp -a "$fresh/." "$target/"
chmod 755 "$target"
put_back "$kept"
# A copy that came through Windows has lost the Linux file rights, perhaps also the line endings.
git -C "$target" add -A
git -C "$target" ls-files -z | (cd "$target" && xargs -0 chmod 644 --)
find "$target" -path "$target/.git" -prune -o -type f \( -name '*.sh' -o -name '*.py' -o -name '*.nix' -o -name '*.json' \) -not -path '*/.studio/*' -print0 \
  | xargs -0 sed -i 's/\r$//'
find "$target/scripts" "$target/installer/linux" -name '*.sh' -exec chmod 755 {} +
git -C "$target" config core.fileMode true
commit "ISO DAW Builder $(cat "$target/VERSION")"
replaced=""

# 4. A command to start it
# The menu also goes outside the folder of the builder, for when the builder is not complete.
spare="$HOME/.local/share/iso-daw-builder"
mkdir -p "$HOME/.local/bin" "$spare"
for file in menu.sh clean.py get.sh check.sh; do install -m 755 "$target/installer/linux/$file" "$spare/$file"; done
cat >"$HOME/.local/bin/iso-daw-builder" <<EOF
#!/bin/sh
start="$target/installer/linux/start.sh"
if [ ! -f "\$start" ]; then
  echo "The builder in $target is not complete. Run the installer again; it keeps your settings." >&2
  if [ -f "$spare/menu.sh" ] && { [ "\$1" = --menu ] || [ -t 0 ]; }; then exec bash "$spare/menu.sh" --target "$target"; fi
  exit 1
fi
exec "\$start" "\$@"
EOF
chmod 755 "$HOME/.local/bin/iso-daw-builder"
if [ -z "${WSL_DISTRO_NAME:-}" ]; then
  mkdir -p "$HOME/.local/share/applications"
  cat >"$HOME/.local/share/applications/iso-daw-builder.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=ISO DAW Builder
Comment=Edit DAW-OS and export a bootable ISO
Exec=$HOME/.local/bin/iso-daw-builder --open
Terminal=true
Categories=Development;AudioVideo;
EOF
fi

# 5. Hardware virtualisation makes the boot test take minutes instead of an hour
if [ -e /dev/kvm ] && [ ! -w /dev/kvm ]; then
  if agree "Let your user use hardware virtualisation, for a quick boot test?"; then
    sudo usermod -aG kvm "$(id -un)"
    say "This works after you log in again (on Windows: after 'wsl --shutdown')."
  fi
fi
bash "$target/installer/linux/check.sh" --problems || true
say "Installed. Start it with: ~/.local/bin/iso-daw-builder --open"
say "Check this computer: --check. Menu to update, repair and clean up: --menu. Remove: --remove."
