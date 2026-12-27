"""Which version of the builder this is, and whether GitHub has a newer one.

An old builder makes good ISOs, but without what came later. Nothing else would tell you.
"""
import datetime
import json
import re
import shutil
import threading
import urllib.request
from pathlib import Path

NEWEST = "https://raw.githubusercontent.com/SannyGrooves/Nix-DAW-OS/main/nixdaw/VERSION"


def version(root):
    try:
        return (Path(root) / "VERSION").read_text().strip()
    except OSError:
        return ""


def keep_copy(root, home=None):
    """A copy of the settings outside the builder's folder, one for each day, for when that folder is
    emptied. install.sh offers the newest. Only for the installed builder, not for a clone."""
    home = Path(home or Path.home())
    if Path(root).resolve() != (home / "iso-daw-builder").resolve():
        return
    folder = home / ".local/share/iso-daw-builder/settings"
    try:
        folder.mkdir(parents=True, exist_ok=True)
        part = folder / "part"
        shutil.copyfile(Path(root) / "profile.json", part)
        part.replace(folder / f"{datetime.date.today()}.json")
        # The newest of these two. What is gone from the builder stays here.
        if json.loads((Path(root) / "profile.json").read_text()).get("customModule"):
            shutil.copyfile(Path(root) / "payload/custom.nix", folder / "custom.nix")
        if (Path(root) / "profiles").is_dir():
            shutil.copytree(Path(root) / "profiles", folder / "profiles", dirs_exist_ok=True, ignore=shutil.ignore_patterns(".*"))
        for old in sorted(folder.glob("*.json"))[:-10]:
            old.unlink()
    except (OSError, ValueError, shutil.Error):
        pass  # a copy that fails must not stop you from saving


def numbers(text):
    """"1.10.2" as (1, 10, 2), or None when it is no version."""
    return tuple(map(int, text.split("."))) if re.fullmatch(r"\d{1,4}(\.\d{1,4}){1,3}", text) else None


def download():
    with urllib.request.urlopen(NEWEST, timeout=8) as answer:
        return answer.read(64).decode("ascii", "replace").strip()


class Newest:
    def __init__(self, root, fetch=download):
        self.root = root
        self.fetch = fetch
        self.lock = threading.Lock()
        self.found = None

    def newer(self):
        """The newer version, or None. Without internet it is None, and the next call asks again."""
        with self.lock:
            if self.found is None:
                try:
                    self.found = self.fetch()
                except (OSError, ValueError):
                    return None
        here, there = numbers(version(self.root)), numbers(self.found)
        return self.found if here and there and there > here else None
