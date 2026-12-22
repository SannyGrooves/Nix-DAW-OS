"""Search in the packages of the pinned NixOS release.

NixOS publishes a list with every release. It is downloaded once for each flake.lock and
kept as a small file, so a search needs neither Nix nor much memory.
"""
import json
import os
import re
import subprocess
import tempfile
import threading
import urllib.request
from pathlib import Path

RELEASE = re.compile(r"https://releases\.nixos\.org/nixos/[0-9.]+/(nixos-[A-Za-z0-9.]+)/nixexprs\.tar\.xz")
NIX = ["nix", "--extra-experimental-features", "nix-command flakes"]


def locked(project):
    """The pinned release: {"url", "name", "revision", "date"}; empty when it is not a release."""
    try:
        lock = json.loads((Path(project) / "flake.lock").read_text())
        node = lock["nodes"][lock["nodes"][lock["root"]]["inputs"]["nixpkgs"]]["locked"]
    except (OSError, ValueError, KeyError, TypeError):
        return {}
    found = RELEASE.fullmatch(node.get("url", ""))
    if not found:
        return {}
    name = found.group(1)
    return {"url": node["url"], "name": name, "revision": name.rsplit(".", 1)[-1], "date": node.get("lastModified")}


def compact(raw):
    """[name, version, description, unfree] for each package, from NixOS's own list."""
    rows = []
    for name, package in json.loads(raw)["packages"].items():
        meta = package.get("meta", {})
        if meta.get("broken") or meta.get("insecure"):
            continue
        if meta.get("available") is False and not meta.get("unfree"):
            continue
        description = " ".join(str(meta.get("description") or "").split())[:200]
        rows.append([name, str(package.get("version") or ""), description, bool(meta.get("unfree"))])
    return rows


def decompress(project, data):
    """The list is packed with Brotli, which Python cannot read. The pinned release has the tool."""
    tool = subprocess.run([*NIX, "build", "--no-link", "--print-out-paths", "--inputs-from", ".", "nixpkgs#brotli.out"],
                          cwd=project, capture_output=True, text=True)
    if tool.returncode != 0:
        raise OSError("could not get the unpacking tool: " + tool.stderr.strip()[-200:])
    path = Path(tool.stdout.split()[0]) / "bin" / "brotli"
    done = subprocess.run([str(path), "--decompress", "--stdout"], input=data, capture_output=True)
    if done.returncode != 0:
        raise OSError("the package list is damaged; try again")
    return done.stdout


def download(url):
    with urllib.request.urlopen(url, timeout=60) as answer:
        return answer.read()


class Index:
    def __init__(self, project, fetch=download, unpack=None):
        self.project = Path(project)
        self.fetch = fetch
        self.unpack = unpack or (lambda data: decompress(self.project, data))
        self.lock = threading.Lock()
        self.name = None  # release the rows below belong to
        self.rows = []
        self.error = None
        self.busy = False

    def _file(self, release):
        return self.project / ".studio" / f"packages-{release['name']}.json"

    def _use(self, release, rows):
        # Lower-case text next to each row: searching it is quick.
        self.rows = [(name.lower(), description.lower(), [name, version, description, unfree])
                     for name, version, description, unfree in rows]
        self.name, self.error = release["name"], None

    def prepare(self):
        """Load the list for the current flake.lock; download it in the background if needed."""
        release = locked(self.project)
        with self.lock:
            if not release:
                self.error = "flake.lock does not point to a NixOS release"
                return
            if self.name == release["name"] or self.busy:
                return
            file = self._file(release)
            if file.is_file():
                try:
                    return self._use(release, json.loads(file.read_text()))
                except (ValueError, TypeError):
                    file.unlink()
            self.busy, self.error = True, None
        threading.Thread(target=self._download, args=(release, file), daemon=True).start()

    def _download(self, release, file):
        try:
            rows = compact(self.unpack(self.fetch(release["url"].replace("nixexprs.tar.xz", "packages.json.br"))))
            file.parent.mkdir(exist_ok=True)
            handle, temporary = tempfile.mkstemp(dir=file.parent)
            with os.fdopen(handle, "w") as out:
                json.dump(rows, out, separators=(",", ":"))
            os.replace(temporary, file)
            for old in file.parent.glob("packages-*.json"):
                if old != file:
                    old.unlink()
            with self.lock:
                self._use(release, rows)
        except (OSError, ValueError, KeyError) as error:
            self.error = f"the package list could not be downloaded: {error}"
        finally:
            self.busy = False

    def state(self):
        return "ready" if self.rows and not self.busy else "loading" if self.busy else "missing"

    def search(self, query, most=40):
        words = query.lower().split()
        if not words:
            return []
        found = []
        for name, description, row in self.rows:
            if all(word in name or word in description for word in words):
                last = name.rsplit(".", 1)[-1]
                first = words[0]
                rank = 0 if last == first else 1 if last.startswith(first) else 2 if first in name else 3
                found.append((rank, name.count("."), len(name), name, row))
        found.sort(key=lambda item: item[:4])
        return [dict(zip(("name", "version", "description", "unfree"), item[4])) for item in found[:most]]

    def unknown(self, wanted):
        """Names that are not in the release. Empty while the list is not there."""
        if not self.rows:
            return []
        known = {row[2][0] for row in self.rows}
        return [name for name in wanted if name not in known]

    def unfree(self, wanted):
        paid = {row[2][0] for row in self.rows if row[2][3]}
        return [name for name in wanted if name in paid]
