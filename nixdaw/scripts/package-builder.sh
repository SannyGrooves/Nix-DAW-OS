#!/usr/bin/env bash
# Make the builder ready to hand out: a folder and a zip with the source and the installers.
#   scripts/package-builder.sh [folder]        default: ../build
#   scripts/package-builder.sh --publish       also renew ../iso-daw-builder/iso-daw-builder.zip, the download in the README
# Only files that git tracks go in, without your own programs and pictures.
set -euo pipefail
cd "$(dirname "$0")/.."
publish=false
[ "${1:-}" != --publish ] || { publish=true; shift; }
out=${1:-../build}
version=$(cat VERSION)
git rev-parse --is-inside-work-tree >/dev/null
mkdir -p "$out"
out=$(cd "$out" && pwd)
name=iso-daw-builder

python3 - "$out" "$name" "$version" <<'PY'
import hashlib, json, re, shutil, subprocess, sys, zipfile
from pathlib import Path

out, name, version = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
folder = out / name
marker = folder / "source" / "tools" / "studio" / "studio.py"
if folder.exists():
    if not marker.is_file():
        sys.exit(f"{folder} exists and was not made by this script. Move it away first.")
    shutil.rmtree(folder)

personal = re.compile(r"payload/.*\.(exe|msi|zip)|payload/custom\.nix|payload/files/.*|profiles/.*|branding/(logo|wallpaper|bootImage)\..*", re.I)
files = subprocess.run(["git", "ls-files", "-z"], capture_output=True, check=True).stdout.decode().split("\0")
files = [f for f in files if f and not personal.fullmatch(f)]
for file in files:
    target = folder / "source" / file
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(file, target)

# The settings of this project, without the files that were left out.
profile = json.loads((folder / "source/profile.json").read_text())
if profile.get("apps") or profile.get("plugins") or profile.get("pluginFolders") or profile.get("customModule") or profile.get("icons", {}).get("set") == "import" or any(profile.get("branding", {}).get(k) for k in ("logo", "wallpaper", "bootImage")):
    profile["apps"] = []
    profile.pop("pluginFolders", None)
    profile["plugins"] = []
    profile["customModule"] = ""
    if profile.get("icons", {}).get("set") == "import":
        profile["icons"] = {"set": "daw-os-glass", "theme": "", "sha256": ""}
    profile["branding"].update(logo="", wallpaper="", bootImage="")
    (folder / "source/profile.json").write_text(json.dumps(profile, indent=2) + "\n")

shutil.move(folder / "source/installer/windows/Install.cmd", folder / "Install ISO DAW Builder.cmd")
shutil.copy(folder / "source/installer/README.md", folder / "README.md")
shutil.copy("../LICENSE", folder / "LICENSE.txt")
for path in [*folder.rglob("*.cmd"), *folder.rglob("*.ps1")]:  # Windows line endings
    path.write_bytes(path.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))

archive = out / f"{name}-{version}.zip"
with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as zipped:
    for path in sorted(p for p in folder.rglob("*") if p.is_file()):
        # A fixed date and fixed rights: the same source gives the same zip.
        info = zipfile.ZipInfo(str(path.relative_to(out)), (2026, 1, 1, 0, 0, 0))
        info.compress_type = zipfile.ZIP_DEFLATED
        info.external_attr = (0o755 if path.suffix == ".sh" else 0o644) << 16
        zipped.writestr(info, path.read_bytes())
digest = hashlib.sha256(archive.read_bytes()).hexdigest()
(out / f"{archive.name}.sha256").write_text(f"{digest}  {archive.name}\n")
print(f"{folder}\n{archive} ({archive.stat().st_size // 1024} KiB, {len(files)} source files)")
PY

if $publish; then
  mkdir -p ../iso-daw-builder
  cp "$out/$name-$version.zip" "../iso-daw-builder/$name.zip"
  (cd ../iso-daw-builder && sha256sum "$name.zip" >"$name.zip.sha256")
  echo "../iso-daw-builder/$name.zip is version $version. Commit it."
fi
