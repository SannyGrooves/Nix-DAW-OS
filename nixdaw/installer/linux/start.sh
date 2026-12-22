#!/usr/bin/env bash
# Start ISO DAW Builder.
#   start.sh            start it and print the address
#   start.sh --open     also open the browser
#   start.sh --address  print the address of the one that is running; fails when there is none
set -euo pipefail
cd "$(dirname "$0")/../.."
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
if [ "${1:-}" = --address ]; then
  running && cat "$file"
  exit
fi
if running; then
  echo "It is running already: $(cat "$file")"
  [ "${1:-}" != --open ] || xdg-open "$(cat "$file")" >/dev/null 2>&1 || true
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
  (for _ in $(seq 1 50); do [ -s "$file" ] && exec xdg-open "$(cat "$file")" >/dev/null 2>&1; sleep 0.2; done) &
fi
port=8642
# Another program may use the usual port; 0 lets the system choose a free one.
python3 -c 'import socket; s = socket.socket(); s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1); s.bind(("127.0.0.1", 8642))' 2>/dev/null || port=0
trap 'rm -f "$file"' EXIT
python3 tools/studio/studio.py --project "$PWD" --port "$port" --address-file "$file"
