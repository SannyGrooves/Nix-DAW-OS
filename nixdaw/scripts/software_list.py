#!/usr/bin/env python3
"""List the software in a system with versions, licences and home pages.

    python3 scripts/software_list.py SYSTEM_PATH > software.csv
    python3 scripts/software_list.py SYSTEM_PATH --format cyclonedx > software.cdx.json

The licences come from the package list NixOS publishes with the pinned release. A program
that is not in that list is written with the licence "NOT FOUND", for a person to look up.
"""
import argparse
import collections
import csv
import json
import re
import subprocess
import sys
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools/studio"))
import packages  # noqa: E402

OUTPUTS = r"-(lib|dev|bin|out|man|doc|info|data|debug|dist|static|devdoc|modules|getent|login|mount|swap|terminfo|libgcc|libgomp|withRecommended|tools|python|gst|browser|cups|zstd|xz|fish-completions|pam|nss|su|env|share|ntfs3g|libcap|locales|libs|hplip|jack|kmod|libssh2|tests)$"
VERSION = re.compile(r"(?P<name>.+?)-(?P<version>v?[0-9][A-Za-z0-9.+_~-]*|unstable-.+)$")
GENERATED = re.compile(r".*\.(conf|rules|preset|service|json|xml|sh|conf\.d)$|nixos-system-.*|etc-.*|initrd-.*|graphics-drivers-.*")
# Sets whose names look like those of unrelated programs, such as R's "fc".
SETS = re.compile(r"(kdePackages|python3[0-9]*Packages|perl[0-9]*Packages|gst_all_1|linuxPackages|xorg|qt6|libsForQt5|lua[0-9]*Packages)\.[^.]+$|[^.]+$")
# Not in NixOS's list, or listed there without a licence. From nixpkgs or this repository.
KNOWN = json.loads((Path(__file__).parent / "licences.json").read_text())


def licence_text(given, inside=False):
    """NixOS writes a licence as a name, a record, a list, or records joined by AND, OR and WITH."""
    if not given:
        return ""
    if isinstance(given, str):
        return given
    if isinstance(given, list):
        given = {"licenses": given, "operator": "AND"}
    if "exception" in given:
        return f"{licence_text(given['license'], True)} WITH {licence_text(given['exception'], True)}"
    if "licenses" in given:
        parts = sorted({licence_text(one, True) for one in given["licenses"]} - {""})
        text = f" {given['operator']} ".join(parts)
        return f"({text})" if inside and len(parts) > 1 else text
    return given.get("spdxId") or given.get("shortName") or given.get("fullName") or ""


def index(raw):
    """name-version, and the name alone, to (licences, home page)."""
    exact, loose = {}, {}
    for attribute, package in json.loads(raw)["packages"].items():
        meta = package.get("meta", {})
        text = licence_text(meta.get("license"))
        home = meta.get("homepage") or ""
        value = (text, home[0] if isinstance(home, list) else home)
        if not text:
            continue
        exact.setdefault(package.get("name"), value)
        if SETS.fullmatch(attribute):
            for key in (package.get("pname"), attribute.rsplit(".", 1)[-1]):
                loose.setdefault(key, value)
    return exact, loose


def look_up(name, exact, loose):
    """(package name, version, licences, home page), or None for a file Nix generated."""
    if GENERATED.fullmatch(name):
        return None
    while True:
        found = VERSION.match(name)
        if name in exact and found:
            return found["name"], found["version"], *exact[name]
        shorter = re.sub(OUTPUTS, "", name)
        if shorter == name:
            break
        name = shorter
    if not found:
        return None
    base = re.sub(r"^python3\.[0-9]+-|^perl5\.[0-9.]+-", "", found["name"])
    for key in (found["name"], base, base.lower(), re.sub(r"-(unwrapped|wrapped|wrapper|minimal|with-.*)$", "", base), re.sub(r"^lib", "", base)):
        if key in loose:
            return found["name"], found["version"], *loose[key]
    for key, licence in KNOWN.items():
        if re.fullmatch(key, found["name"]):
            return found["name"], found["version"], licence, ""
    return found["name"], found["version"], "NOT FOUND", ""


def cyclonedx(rows, system):
    """The same list in the format CycloneDX 1.6, which other programs read."""
    components = []
    for number, (name, version, licence, home) in enumerate(rows, 1):
        part = {"type": "library", "bom-ref": f"part-{number}", "name": name, "version": version, "purl": f"pkg:nix/{urllib.parse.quote(name)}@{urllib.parse.quote(version)}"}
        if licence != "NOT FOUND":
            part["licenses"] = [{"license": {"name": licence}}]
        if home:
            part["externalReferences"] = [{"type": "website", "url": home}]
        components.append(part)
    return {"bomFormat": "CycloneDX", "specVersion": "1.6", "version": 1,
            "metadata": {"component": {"type": "operating-system", "name": re.sub(r"^/nix/store/[a-z0-9]{32}-", "", system)}}, "components": components}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("system")
    parser.add_argument("--strict", action="store_true", help="fail when a licence is missing")
    parser.add_argument("--format", choices=("csv", "cyclonedx"), default="csv")
    args = parser.parse_args()
    release = packages.locked(ROOT)
    raw = packages.decompress(ROOT, packages.download(release["url"].replace("nixexprs.tar.xz", "packages.json.br")))
    exact, loose = index(raw)
    paths = subprocess.run([*packages.NIX, "path-info", "--recursive", args.system], capture_output=True, text=True, check=True).stdout.split()
    rows, generated = set(), 0
    for path in paths:
        row = look_up(re.sub(r"^/nix/store/[a-z0-9]{32}-", "", path), exact, loose)
        if row:
            rows.add(row)
        else:
            generated += 1
    ordered = sorted(rows, key=lambda r: (r[0].lower(), r[1]))
    if args.format == "cyclonedx":
        json.dump(cyclonedx(ordered, args.system), sys.stdout, indent=1)
    else:
        out = csv.writer(sys.stdout)
        out.writerow(["package", "version", "licence", "home page"])
        out.writerows(ordered)
    count = collections.Counter(r[2] == "NOT FOUND" for r in rows)
    print(f"{len(rows)} packages, {count[True]} without a licence, {generated} generated files not listed", file=sys.stderr)
    return 1 if args.strict and count[True] else 0


if __name__ == "__main__":
    sys.exit(main())
