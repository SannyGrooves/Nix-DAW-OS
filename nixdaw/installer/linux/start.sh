#!/usr/bin/env bash
# Start ISO DAW Builder.
#   start.sh            start it and print the address
#   start.sh --open     also open the browser
#   start.sh --address  print the address of the one that is running; fails when there is none
#   start.sh --check    is this computer ready to build? changes nothing
#   start.sh --update   get the newest builder from GitHub; your settings stay
#   start.sh --menu     install or repair, update, delete temporary files
#   start.sh --clean    only delete temporary and unused files; asks first
#   start.sh --remove   remove the builder; asks first
set -euo pipefail
cd "$(dirname "$0")/../.."
case "${1:-}" in
  "" | --open | --address) ;;
  --check) exec bash installer/linux/check.sh ;;
  --update) shift; exec bash installer/linux/update.sh "$@" ;;
  --menu) exec bash installer/linux/menu.sh --target "$PWD" ;;
  --clean) shift; exec python3 installer/linux/clean.py --target "$PWD" "$@" ;;
  --remove) shift; exec bash installer/linux/uninstall.sh "$@" ;;
  -h | --help) sed -n '2,/^set /{/^#/s/^# \{0,1\}//p}' installer/linux/start.sh; exit ;;
  *) echo "unknown option: $1 (see --help)" >&2; exit 2 ;;
esac
state="${XDG_RUNTIME_DIR:-$HOME/.cache}/iso-daw-builder"
file="$state/address"

running() {
  [ -s "$file" ] && python3 - "$(cat "$file")" <<'PY'
import sys, urllib.request
try:
    urllib.request.urlopen(sys.argv[1], timeout=3).close()
except OSError:
    sys.exit(1)
PY
}
# In WSL the browser of Windows. The address goes in single quotes and holds only letters,
# digits and :/.?=_- (studio.py makes it).
browse() {
  local address
  address=$(cat "$file")
  if [ -n "${WSL_DISTRO_NAME:-}" ] && command -v powershell.exe >/dev/null; then
    powershell.exe -NoProfile -Command "Start-Process '$address'" </dev/null >/dev/null 2>&1
  else
    xdg-open "$address" >/dev/null 2>&1
  fi
}
if [ "${1:-}" = --address ]; then
  running && cat "$file"
  exit
fi
if running; then
  echo "It is running already: $(cat "$file")"
  [ "${1:-}" != --open ] || browse || true
  exit 0
fi

for profile in /nix/var/nix/profiles/default/etc/profile.d/nix-daemon.sh "$HOME/.nix-profile/etc/profile.d/nix.sh"; do
  if ! command -v nix >/dev/null && [ -f "$profile" ]; then
    set +u; . "$profile"; set -u
  fi
done
command -v nix >/dev/null || { echo "Nix is not installed. Run the installer again." >&2; exit 1; }

mkdir -p "$state"
chmod 700 "$state"
rm -f "$file"
if [ "${1:-}" = --open ]; then
  (for _ in $(seq 1 50); do [ ! -s "$file" ] || { browse || true; break; }; sleep 0.2; done) &
fi
port=8642
# Another program may use the usual port; 0 lets the system choose a free one.
python3 -c 'import socket; s = socket.socket(); s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1); s.bind(("127.0.0.1", 8642))' 2>/dev/null || port=0
trap 'rm -f "$file"' EXIT
python3 tools/studio/studio.py --project "$PWD" --port "$port" --address-file "$file"
