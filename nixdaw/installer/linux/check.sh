#!/usr/bin/env bash
# Is this computer ready to build an ISO? Changes nothing. Also works before the builder is installed.
#   check.sh             everything
#   check.sh --problems  only what needs attention, and no test of the internet connection
# Ends with 1 when something has to be repaired first.
set -uo pipefail
short=false
case "${1:-}" in
  "") ;;
  --problems) short=true ;;
  *) echo "unknown option: $1" >&2; exit 2 ;;
esac
project=$(cd "$(dirname "$0")/../.." && pwd -P)
# The tests put other files here.
meminfo=${IDB_MEMINFO:-/proc/meminfo}
release=${IDB_KERNEL:-$(uname -r)}
kvm=${IDB_KVM:-/dev/kvm}
windows_disk=${IDB_WINDOWS_DISK:-/mnt/c}

bad=0
ok() { $short || printf '  ok    %s\n' "$*"; }
note() { printf '  note  %s\n' "$*"; }
fail() { printf '  FAIL  %s\n' "$*"; bad=$((bad + 1)); }
free_gib() { df -Pk "$1" 2>/dev/null | awk 'NR==2 {print int($4 / 1048576)}'; }

$short || echo "ISO DAW Builder $(cat "$project/VERSION" 2>/dev/null)"

# The computer
if [ "$(uname -m)" = x86_64 ]; then ok "64-bit Intel or AMD processor"; else fail "A 64-bit Intel or AMD computer is needed."; fi
wsl=false
case "$release" in
  *[Mm]icrosoft*)
    wsl=true
    # WSL 1 says 4.4.0-19041-Microsoft, WSL 2 says 6.6.87.2-microsoft-standard-WSL2.
    case "$release" in
      *-Microsoft) fail "This Linux uses WSL 1. In PowerShell: wsl --set-version ${WSL_DISTRO_NAME:-Ubuntu} 2" ;;
      *) ok "WSL 2" ;;
    esac ;;
esac
case "$project" in
  /mnt/[a-z]/*) note "This folder is on a Windows disk, where builds are slow and fail. install.sh puts the builder in your Linux home folder." ;;
esac

memory=$(awk '/^MemTotal:/ {print int($2 / 1048576 + 0.5)}' "$meminfo" 2>/dev/null)
if [ "${memory:-0}" -ge 7 ]; then ok "$memory GiB of memory"
else
  more=""; ! $wsl || more=" Raise memory= in %UserProfile%\\.wslconfig if the PC has more."
  note "${memory:-?} GiB of memory. Use the quick test or no test before an export.$more"
fi
cores=$(nproc)
if [ "$cores" -ge 4 ]; then ok "$cores processors"; else note "$cores processors. It works, but a build takes longer; 4 or more is better."; fi

# The disk. In WSL, Linux sees a virtual disk of up to 1 TB, so the Windows disk counts too.
store=/nix/store; [ -d "$store" ] || store=/
room=$(free_gib "$store"); where="for Linux"
if $wsl; then
  windows=$(free_gib "$windows_disk")
  if [ -n "$windows" ] && [ "$windows" -lt "${room:-0}" ]; then room=$windows; where="on the Windows disk C:"; fi
fi
if [ "${room:-0}" -lt 10 ]; then fail "Only ${room:-?} GiB free $where. A first build needs 30, a later one 10."
elif [ "$room" -lt 30 ]; then note "$room GiB free $where. Enough for a later build; a first one needs 30."
else ok "$room GiB free $where"; fi

# Programs
missing=()
for tool in git python3 curl xz; do command -v "$tool" >/dev/null || missing+=("$tool"); done
if [ ${#missing[@]} -gt 0 ]; then note "Not installed yet: ${missing[*]}. The installer adds them."
elif python3 -c 'import sys; sys.exit(sys.version_info < (3, 10))'; then ok "Git, Python, curl and xz"
else fail "Python 3.10 or newer is needed (Ubuntu 22.04 or newer has it)."; fi

for profile in /nix/var/nix/profiles/default/etc/profile.d/nix-daemon.sh "$HOME/.nix-profile/etc/profile.d/nix.sh"; do
  if ! command -v nix >/dev/null && [ -f "$profile" ]; then set +u; . "$profile"; set -u; fi
done
if ! command -v nix >/dev/null; then note "Nix is not installed yet. The installer adds it."
elif timeout 30 nix --extra-experimental-features "nix-command flakes" store info >/dev/null 2>&1; then ok "Nix works"
elif $wsl && [ ! -d /run/systemd/system ]; then
  fail "The Nix service does not run, because systemd is off. Guide 01 (docs/), under Problems, turns it on."
else fail "Nix is installed, but its service does not answer. Try: sudo systemctl restart nix-daemon"; fi

# Hardware virtualisation: only the test of the finished ISO needs it
if [ -r "$kvm" ] && [ -w "$kvm" ]; then ok "Hardware virtualisation, for a quick boot test"
elif [ -e "$kvm" ]; then
  again="log out and in again"; ! $wsl || again="run in PowerShell: wsl --shutdown"
  note "Your user may not use hardware virtualisation yet, so the boot test is slow. Run: sudo usermod -aG kvm \$USER, then $again"
else
  how="Turn on virtualisation in the PC's firmware settings."
  ! $wsl || how="$how In %UserProfile%\\.wslconfig, nestedVirtualization must not be false."
  note "No hardware virtualisation, so the boot test is very slow. $how"
fi

if ! $short && command -v curl >/dev/null; then
  if curl -fsS -m 15 -o /dev/null https://cache.nixos.org/nix-cache-info 2>/dev/null; then ok "The download server of NixOS answers"
  else fail "cache.nixos.org does not answer. Check the internet connection, VPN or firewall."; fi
fi

if [ "$bad" -gt 0 ]; then echo "Repair what says FAIL first."; exit 1; fi
$short || echo "Ready."
