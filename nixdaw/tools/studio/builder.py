"""Which version of the builder this is, and whether GitHub has a newer one.

An old builder makes good ISOs, but without what came later. Nothing else would tell you.
"""
import re
import threading
import urllib.request
from pathlib import Path

NEWEST = "https://raw.githubusercontent.com/SannyGrooves/Nix-DAW-OS/main/nixdaw/VERSION"


def version(root):
    try:
        return (Path(root) / "VERSION").read_text().strip()
    except OSError:
        return ""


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
