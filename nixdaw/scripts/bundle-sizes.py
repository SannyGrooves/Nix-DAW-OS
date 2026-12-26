#!/usr/bin/env python3
"""How much each bundle of lib/bundles.json adds to the ISO. Writes "megabytes" into that file.

  scripts/bundle-sizes.py SYSTEM ISO    a built system with the standard programs, and its ISO file

Run it after an update of NixOS. Asks the cache of NixOS for the sizes; downloads no programs.
The size on the ISO is an estimate: what is new, packed as tightly as the rest of that ISO.
"""
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CACHE = "https://cache.nixos.org"
FILE = ROOT / "lib" / "bundles.json"


def nix(*args):
    return subprocess.run(["nix", "--extra-experimental-features", "nix-command flakes", *args], check=True, stdout=subprocess.PIPE, text=True).stdout


def ready(path):
    """Is it in the cache, so that nobody has to compile it?"""
    code = os.path.basename(path).split("-")[0]
    try:
        with urllib.request.urlopen(f"{CACHE}/{code}.narinfo", timeout=30):
            return True
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return False
        raise


def closure(paths, *store):
    """Everything these paths need: {path: size in bytes}."""
    found = json.loads(nix("path-info", *store, "--recursive", "--json", "--json-format", "1", *paths))
    return {os.path.basename(path): info["narSize"] for path, info in found.items()}


def main():
    system, iso = sys.argv[1:]
    bundles = json.loads(FILE.read_text())
    there = closure([os.path.realpath(system)])
    packed = os.path.getsize(iso) / sum(there.values())
    names = {key: b["daws"] + b["plugins"] + b["packages"] for key, b in bundles.items()}
    outputs = json.loads(nix("eval", "--json", f"path:{ROOT}#nixosConfigurations.iso.pkgs", "--apply", f"""p:
      let at = name: builtins.foldl' (set: part: set.${{part}}) p (builtins.filter builtins.isString (builtins.split "[.]" name));
          # What NixOS puts in a system: the outputs a package asks for.
          outs = pkg: map (o: pkg.${{o}}.outPath) (pkg.meta.outputsToInstall or [ "out" ]);
      in builtins.mapAttrs (_: list: builtins.concatMap (name: outs (at name)) list) (builtins.fromJSON ''{json.dumps(names)}'')"""))
    late = [path for paths in outputs.values() for path in paths if not ready(path)]
    if late:
        sys.exit("Not in the cache of NixOS, so these would be compiled. Leave them out:\n  " + "\n  ".join(late))
    for key, paths in outputs.items():
        new = {path: size for path, size in closure(paths, "--store", CACHE).items() if path not in there}
        bundles[key]["megabytes"] = round(sum(new.values()) * packed / 1e6 / 10) * 10
        print(f"{bundles[key]['title']}: {sum(new.values()) / 1e6:.0f} MB unpacked, about {bundles[key]['megabytes']} MB on the ISO")
    text = json.dumps(bundles, indent=2, ensure_ascii=False)
    for bundle in bundles.values():  # short lists on one line
        for part in ("daws", "plugins", "packages"):
            text = text.replace(json.dumps({part: bundle[part]}, indent=2)[4:-2].replace("\n  ", "\n    ").strip(), f'"{part}": {json.dumps(bundle[part])}')
    FILE.write_text(text + "\n")


if __name__ == "__main__":
    main()
