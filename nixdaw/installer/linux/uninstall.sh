#!/usr/bin/env bash
# Remove ISO DAW Builder. Exported ISO files elsewhere, and Nix itself, stay.
#   uninstall.sh [--everything] [--yes]     --everything also removes your settings and history
set -euo pipefail
target=$(cd "$(dirname "$0")/../.." && pwd -P)
everything=false
yes=false
for option in "$@"; do
  case "$option" in
    --everything) everything=true ;;
    --yes) yes=true ;;
    *) echo "unknown option: $option" >&2; exit 2 ;;
  esac
done
[ -f "$target/tools/studio/studio.py" ] && [ -f "$target/VERSION" ] || { echo "Stopped: $target is not the builder." >&2; exit 1; }
if [ "$(git -C "$target" rev-parse --show-toplevel 2>/dev/null)" != "$target" ]; then
  echo "Stopped: $target is part of a larger project. Remove it by hand." >&2
  exit 1
fi
if bash "$target/installer/linux/start.sh" --address >/dev/null 2>&1; then
  echo "Stopped: the builder is running. Close its window first, or press Ctrl+C in it. Nothing was removed." >&2
  exit 1
fi
if ! $yes; then
  if $everything; then what="$target, with your settings, pictures, programs and history"; else what="the program in $target; your settings are kept in $target-settings"; fi
  read -r -p "Remove $what? [y/N] " answer </dev/tty
  [[ $answer == [yYjJ]* ]] || { echo "Nothing was removed."; exit 0; }
fi
cd /
# First another name, in one step. When something stops the rest, no half builder is left behind that
# still starts, but without your settings.
going=$(mktemp -d "$target.removing.XXXXXX")
mv -T "$target" "$going"
if ! $everything; then
  keep="$target-settings"
  [ ! -e "$keep" ] || keep="$keep-$(date +%Y%m%d-%H%M%S)"
  mkdir -p "$keep"
  for item in profile.json flake.lock payload branding profiles .studio/history dist; do
    if [ -e "$going/$item" ]; then
      mkdir -p "$keep/$(dirname "$item")"
      mv "$going/$item" "$keep/$item"
    fi
  done
  echo "Your settings are in $keep."
fi
find "$going" -type d ! -w -exec chmod u+w {} + 2>/dev/null || true # otherwise their files cannot go
rm -rf "$going" || echo "Note: a part of $going could not be deleted. You can delete that folder yourself." >&2
spare="$HOME/.local/share/iso-daw-builder"
! $everything || rm -rf "$spare/settings" # else these copies stay: they can be the last ones
for file in menu.sh clean.py get.sh check.sh; do rm -f "$spare/$file"; done
rmdir "$spare" 2>/dev/null || true
rm -f "$HOME/.local/bin/iso-daw-builder" "$HOME/.local/share/applications/iso-daw-builder.desktop"
echo "Removed. To free the disk space of old builds, run: nix store gc"
