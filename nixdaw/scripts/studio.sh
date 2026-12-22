#!/usr/bin/env bash
# Start the branding tool. Open the address it prints in your browser (from Windows too, in WSL).
#   scripts/studio.sh [--port 8642]
set -euo pipefail
cd "$(dirname "$0")/.."
command -v nix >/dev/null || { echo "Nix is not installed: see docs/01-setup-windows11.md" >&2; exit 1; }
exec python3 tools/studio/studio.py --project "$PWD" "$@"
