#!/usr/bin/env bash
# The maintenance menu of ISO DAW Builder: install or repair, update, delete temporary files.
#   menu.sh [--target FOLDER]
# install.sh also puts a copy outside the builder's folder, so that it works when the builder does not.
set -uo pipefail
here=$(cd "$(dirname "$0")" && pwd -P)
target="$HOME/iso-daw-builder"
while [ $# -gt 0 ]; do
  case "$1" in
    --target) target=${2%/}; shift 2 ;;
    *) echo "unknown option: $1" >&2; exit 2 ;;
  esac
done

version() { cat "$1/VERSION" 2>/dev/null || echo unknown; }
complete() { [ -f "$target/tools/studio/studio.py" ] && [ -f "$target/installer/linux/start.sh" ]; }
# This menu can be part of an unpacked download, which then holds a version to install.
package=""
if [ -f "$here/install.sh" ] && [ -f "$here/../../flake.nix" ]; then
  package=$(cd "$here/../.." && pwd -P)
  [ "$package" != "$(cd "$target" 2>/dev/null && pwd -P)" ] || package=""
fi

# From GitHub, also over a builder that is not complete. The menu itself may be replaced meanwhile;
# bash has read all of it by then, because everything is in functions.
download() { bash "$here/get.sh" --target "$target"; }
update() { if complete; then bash "$target/installer/linux/update.sh"; else download; fi; }
install() {
  if [ -n "$package" ]; then bash "$package/installer/linux/install.sh" --target "$target"; else update; fi
}
clean() {
  command -v python3 >/dev/null || { echo "Python is needed for this. Choose Install or repair first." >&2; return 1; }
  python3 "$here/clean.py" --target "$target"
}

main() {
  local choice status
  while :; do
    echo
    echo "ISO DAW Builder: maintenance"
    if complete; then echo "Installed: version $(version "$target")"
    elif [ -e "$target" ]; then echo "The builder in $target is not complete. Choose 1; your settings stay."
    else echo "Not installed yet."; fi
    echo
    echo "  1  Install or repair${package:+ (version $(version "$package"))}"
    echo "  2  Update from GitHub"
    echo "  3  Delete temporary and unused files"
    echo "  4  Check this computer"
    echo "  5  Start the builder"
    echo "  0  Close"
    read -r -p "Your choice: " choice || { echo; exit 0; }
    status=0
    case "$choice" in
      1) install || status=$? ;;
      2) update || status=$? ;;
      3) clean || status=$? ;;
      4) bash "$here/check.sh" ;;
      5) if complete; then exec bash "$target/installer/linux/start.sh" --open; fi
         echo "The builder is not complete. Choose 1 first." ;;
      0 | q) exit 0 ;;
      *) echo "Type a number from the list." ;;
    esac
    [ "$status" = 0 ] || echo "That did not finish. The lines above say why. Is the disk full? Then choose 3 first."
  done
}
main
