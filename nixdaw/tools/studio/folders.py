"""VST folders: a whole folder of plug-ins that are ready to use, for the ISO.

The page sends one line of JSON, [["path in the folder", bytes], ...], and then all files after each other.
Here they become a folder in payload/plugins/ again, which git ignores."""
import hashlib
import json
import os
import re
import shutil
import struct
import sys
import tempfile
from pathlib import Path

import rules

sys.path.append(str(Path(__file__).resolve().parents[2] / "pkgs" / "plugin-installer"))
import ready  # noqa: E402

LINE = 32 << 20  # the list of files itself
MOST = 50000  # files


def refuse(message):
    raise rules.Refused({"folder": message})


def listed(source):
    """The first line of an upload, checked: names from a browser must not leave the folder."""
    line = source.readline(LINE)
    try:
        found = json.loads(line)
        paths = [path for path, size in found]
        good = line.endswith(b"\n") and all(type(size) is int and size >= 0 and isinstance(path, str) for path, size in found)
    except (ValueError, TypeError):
        good = False
    if not good:
        refuse("the list of files cannot be read")
    if not paths or len(paths) > MOST:
        refuse(f"a folder with at most {MOST} files")
    for path in paths:
        if re.search(r"[\x00-\x1f\\]", path) or any(part in ("", ".", "..") for part in path.split("/")):
            refuse("a file in it has a name that cannot be used")
        try:
            path.encode()
        except UnicodeEncodeError:
            refuse("a file in it has a name that cannot be used")
    if len(set(paths)) != len(paths):
        refuse("it holds the same file twice")
    if source.tell() + sum(size for _, size in found) != os.fstat(source.fileno()).st_size:
        refuse("the upload is not complete")
    return found


def unpack(upload, parent):
    """Make the folder, without what DAW-OS cannot use. Returns (folder, what ready.look found).

    The folder is None when there is no plug-in for DAW-OS in it."""
    parent.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(dir=parent, prefix=".studio-"))
    try:
        with open(upload, "rb") as source:
            for path, size in listed(source):
                target = folder / path
                try:
                    target.parent.mkdir(parents=True, exist_ok=True)
                    with open(target, "xb") as out:
                        while size:
                            chunk = source.read(min(size, 1 << 20))
                            out.write(chunk)
                            size -= len(chunk)
                except (FileExistsError, NotADirectoryError):
                    refuse("it holds the same file twice")
        found = ready.look(folder)
        if not found["plugins"]:
            shutil.rmtree(folder)
            return None, found
        for path in ready.unwanted(folder):
            path = folder / path
            shutil.rmtree(path) if path.is_dir() else path.unlink()
        folder.chmod(0o755)
        return folder, found
    except BaseException:
        shutil.rmtree(folder, ignore_errors=True)
        raise


def sha256(folder):
    """The checksum Nix gives a folder: of its contents in the NAR format."""
    digest = hashlib.sha256()

    def words(*items):
        for item in items:
            item = os.fsencode(item)
            digest.update(struct.pack("<Q", len(item)) + item + b"\0" * (-len(item) % 8))

    def add(path):
        words("(", "type")
        if path.is_symlink():
            words("symlink", "target", os.readlink(path))
        elif path.is_dir():
            words("directory")
            for name in sorted(os.listdir(path), key=os.fsencode):
                words("entry", "(", "name", name, "node")
                add(path / name)
                words(")")
        else:
            stat = path.stat()
            words("regular", *(["executable", ""] if stat.st_mode & 0o100 else []), "contents")
            digest.update(struct.pack("<Q", stat.st_size))
            with open(path, "rb") as file:
                while chunk := file.read(1 << 20):
                    digest.update(chunk)
            digest.update(b"\0" * (-stat.st_size % 8))
        words(")")

    words("nix-archive-1")
    add(Path(folder))
    return digest.hexdigest()


def size(folder):
    return sum(path.lstat().st_size for path in Path(folder).rglob("*") if path.is_file())


def count(found, system):
    return sum(system in entry["systems"] for entry in found["plugins"])


def used(profile):
    """The folders that go on the ISO. One with only Windows plug-ins does not while Windows programs are off."""
    windows = profile.get("windows", {}).get("enable") is not False
    return [entry for entry in profile.get("pluginFolders", []) if entry["linux"] or windows]
