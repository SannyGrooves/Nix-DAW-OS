#!/usr/bin/env bash
# Make everything a public release needs, in one folder.
#   scripts/release.sh KEY [folder]        default folder: ../release/VERSION
#
# KEY is your private SSH key for signing. It is only read, never copied. Make one once:
#   ssh-keygen -t ed25519 -f ~/.ssh/daw-os-release -C "DAW-OS releases"
# People check a release with ssh-keygen, which Windows 10 and 11, macOS and Linux have.
set -euo pipefail
cd "$(dirname "$0")/.."
key=${1:?"usage: scripts/release.sh KEY [folder]   KEY is your private SSH signing key"}
key=$(realpath "$key")
nix=(nix --extra-experimental-features "nix-command flakes")
stop() { echo "Stopped: $*" >&2; exit 1; }

version=$(python3 -c 'import json; print(json.load(open("profile.json")).get("branding", {}).get("version", "1.0"))')
out=${2:-../release/$version}

# Refuse early: the build takes long.
[ -f "$key" ] && ssh-keygen -y -P "" -f "$key" >/dev/null 2>&1 || ssh-keygen -y -f "$key" >/dev/null || stop "$key is not a private SSH key"
[ -z "$(git status --porcelain -- .)" ] || stop "there are changes that are not committed. A release must match a commit."
[ -f ../LICENSE ] || stop "the repository has no LICENSE file. Choose a licence first."
grep -q "^## $version\b" ../CHANGELOG.md || stop "CHANGELOG.md has no part called \"## $version\"."
[ ! -e "$out" ] || stop "$out exists already. Give a new version number in profile.json."
python3 -m unittest discover -s tools/studio/tests >/dev/null 2>&1 || stop "the builder's tests fail: python3 -m unittest discover -s tools/studio/tests"

part="$out.part"
[ ! -e "$part" ] || stop "$part is left from an earlier attempt. Look at it, then remove it."
mkdir -p "$part/tests"
part=$(realpath "$part")

echo "== Build"
python3 - <<'PY'
import json, sys
if json.load(open("profile.json")).get("plugins"):
    sys.exit("profile.json lists plug-in installers. Most may not be passed on, so remove them before a public release.")
if json.load(open("profile.json")).get("pluginFolders"):
    sys.exit("profile.json lists VST folders. Most plug-ins may not be passed on, so remove them before a public release.")
if json.load(open("profile.json")).get("icons", {}).get("set") == "import":
    print("Note: this release has imported icons. Check that you may pass them on.")
PY
"${nix[@]}" build .#iso -o result-iso
iso=$(readlink -f result-iso/iso/*.iso)
file=$(basename "$iso")

echo "== Start the ISO that will be published, through UEFI and through BIOS"
ovmf=$("${nix[@]}" build .#ovmf --no-link --print-out-paths)
qemu=$("${nix[@]}" build .#qemu --no-link --print-out-paths | head -1)
for firmware in uefi bios; do
  python3 tests/smoke.py "$iso" --ovmf "$ovmf" --qemu "$qemu/bin/qemu-system-x86_64" --firmware "$firmware" \
    --out "test-output/release-$firmware" --result "$part/tests/$firmware.json" ||
    stop "the ISO failed its $firmware test. Nothing was released; see test-output/release-$firmware."
done
entries=$(python3 -c 'import json; print(len(json.load(open("profile.json")).get("boot", {}).get("entries", [])))')
for ((number = 1; number <= entries; number++)); do
  for firmware in uefi bios; do
    python3 tests/smoke.py "$iso" --ovmf "$ovmf" --qemu "$qemu/bin/qemu-system-x86_64" --firmware "$firmware" --entry "$number" --quick \
      --out "test-output/release-$firmware-$number" --result "$part/tests/$firmware-entry-$number.json" ||
      stop "entry $number of the start menu failed its $firmware test. Nothing was released; see test-output/release-$firmware-$number."
  done
done
if [ "${SKIP_INSTALL_TEST:-}" != 1 ]; then
  echo "== Install it on a virtual disk"
  python3 tests/install_test.py "$iso" --ovmf "$ovmf" --qemu "$qemu/bin/qemu-system-x86_64" \
    --out test-output/release-install --result "$part/tests/install.json" ||
    stop "the installation test failed. Nothing was released; see test-output/release-install."
fi

echo "== Software list"
system=$("${nix[@]}" build .#nixosConfigurations.iso.config.system.build.toplevel --no-link --print-out-paths)
python3 scripts/software_list.py --strict "$system" >"$part/software.csv" ||
  stop "a program has no licence in the list. Look it up and add it to scripts/licences.json."

echo "== Copy and sign"
cp --no-preserve=mode,ownership "$iso" "$part/$file"
cmp "$iso" "$part/$file"
cp ../LICENSE "$part/"
git archive --format=tar.gz --prefix="daw-os-$version/" -o "$part/source.tar.gz" HEAD .
tar -tzf "$part/source.tar.gz" | grep -c "/flake.nix$" >/dev/null || stop "the source could not be packed."
awk -v start="## $version" 'index($0, "## ") == 1 { on = (index($0, start) == 1) } on' ../CHANGELOG.md >"$part/CHANGES.md"
cat >"$part/VERIFY.md" <<EOF
# Check this download

In a terminal (PowerShell on Windows), in the folder with these files:

    ssh-keygen -Y verify -f allowed_signers -I daw-os-release -n daw-os -s SHA256SUMS.sig < SHA256SUMS

In PowerShell, which has no "<", use:

    cmd /c "ssh-keygen -Y verify -f allowed_signers -I daw-os-release -n daw-os -s SHA256SUMS.sig < SHA256SUMS"

It must say "Good". Compare the key in allowed_signers with the one on the project's page:
a file next to the download proves nothing by itself. Then compare the checksum:

    sha256sum --check SHA256SUMS                      (Linux)
    Get-FileHash $file                (Windows, compare with SHA256SUMS)
EOF
printf 'daw-os-release namespaces="daw-os" %s\n' "$(ssh-keygen -y -f "$key")" >"$part/allowed_signers"
(cd "$part" && find . -type f ! -name 'SHA256SUMS*' -printf '%P\0' | sort -z | xargs -0 sha256sum >SHA256SUMS)
ssh-keygen -q -Y sign -f "$key" -n daw-os "$part/SHA256SUMS"
(cd "$part" && ssh-keygen -Y verify -f allowed_signers -I daw-os-release -n daw-os -s SHA256SUMS.sig <SHA256SUMS)

mv "$part" "$out"
echo "Release: $(realpath "$out")"
echo "Nothing was uploaded. Publish the line in allowed_signers on the project's page."
