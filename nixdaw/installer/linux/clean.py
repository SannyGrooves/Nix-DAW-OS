#!/usr/bin/env python3
"""Delete what ISO DAW Builder left behind. Shows everything with its size first, then asks.

    clean.py [--target FOLDER]             look, and ask for each group
    clean.py --list                        only look
    clean.py --yes [--unused] [--nix]      no questions. Without the options only temporary files go:
                                           --unused adds installers that are not in the settings,
                                           --nix adds old builds in the Nix store

Also works when the builder itself does not start. Settings, and installers that the settings
name, always stay. Needs nothing but Python, so it can run from a copy outside the builder.
"""
import argparse
import datetime
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

GIB = 1024 ** 3
NIX = ["nix", "--extra-experimental-features", "nix-command flakes"]
MINE = {"profile.json", "payload", "branding", "profiles", "flake.lock"}  # what install.sh sets aside
WORKERS = {"install.sh", "get.sh", "studio.py", "pipeline.py"}


def size(path):
    """The disk space of a file or folder, without following links."""
    try:
        found = path.lstat()
    except OSError:
        return 0
    total = found.st_blocks * 512
    if stat.S_ISDIR(found.st_mode):
        try:
            total += sum(size(child) for child in path.iterdir())
        except OSError:
            pass
    return total


def words(count):
    if count >= GIB:
        return f"{count / GIB:.1f} GiB"
    return f"{max(1, round(count / 1024 ** 2))} MiB" if count >= 1024 ** 2 // 2 else "less than 1 MiB"


def my_folder(path):
    try:
        found = path.lstat()
    except OSError:
        return False
    return stat.S_ISDIR(found.st_mode) and found.st_uid == os.getuid()


def names(folder):
    try:
        return {child.name for child in folder.iterdir()}
    except OSError:
        return set()


def files_in(folder):
    """Regular files below a folder, without following links."""
    for base, _, found in os.walk(folder):
        for name in found:
            path = Path(base, name)
            if path.is_file() and not path.is_symlink():
                yield path


def is_start_of(part, whole):
    """Is `part` the same as `whole`, or a copy of it that stopped halfway?"""
    try:
        a, b = part.stat(), whole.stat()
        if a.st_size > b.st_size:
            return False
        if a.st_size == b.st_size and a.st_mtime_ns == b.st_mtime_ns:
            return True
        with open(part, "rb") as one, open(whole, "rb") as two:
            while chunk := one.read(1 << 20):
                if chunk != two.read(len(chunk)):
                    return False
        return True
    except OSError:
        return False


def working(proc=Path(os.environ.get("IDB_PROC", "/proc"))):  # the tests put another folder here
    """Is the builder, an installation or a build running? Its files are not leftovers."""
    for entry in proc.iterdir():
        if not entry.name.isdigit() or int(entry.name) == os.getpid():
            continue
        try:
            line = (entry / "cmdline").read_bytes().decode(errors="replace").split("\0")
        except OSError:
            continue
        program = os.path.basename(line[0])
        if not re.fullmatch(r"(ba|da)?sh|python3?[0-9.]*", program):
            continue
        # The Windows installer runs install.sh from a file with another name: "bash /tmp/tmp.x --source ...".
        if any(os.path.basename(word) in WORKERS for word in line[1:3]) or line[2:3] == ["--source"]:
            return True
    return False


class Builder:
    def __init__(self, target, temporary):
        self.target, self.temporary = target, temporary
        self.complete = (target / "tools/studio/studio.py").is_file()
        self.studio = target / ".studio"
        try:
            self.profile = json.loads((target / "profile.json").read_text())
            if not isinstance(self.profile, dict):
                self.profile = None
        except (OSError, ValueError):
            self.profile = None

    def listed(self):
        """The files outside the settings that the settings name."""
        found = {f"payload/{app.get('file')}" for app in self.profile.get("apps", [])}
        found |= {f"payload/plugins/{plugin.get('file')}" for plugin in self.profile.get("plugins", [])}
        found |= {f"payload/plugins/{folder.get('file')}" for folder in self.profile.get("pluginFolders", [])}
        if self.profile.get("icons", {}).get("set") == "import":
            found.add("payload/icons/icons.zip")
        return found

    def missing(self):
        return [name for name in self.listed() if not (self.target / name).exists()]

    def only_here(self, folder):
        """Files of the user in a leftover folder that the builder itself does not have (any more)."""
        found = []
        for name in ("profile.json", "payload", "branding", "profiles", ".studio/history", "dist"):
            place = folder / name
            for path in [place] if place.is_file() else files_in(place):
                inside = path.relative_to(folder)
                if path.name != "README.md" and not is_start_of(path, self.target / inside):
                    found.append(str(inside))
        return found

    def leftovers(self):
        """Folders of an installation or update that stopped: (path, what it is)."""
        cache = Path.home() / ".cache"
        for path in sorted(cache.glob("iso-daw-builder-tools.??????")):
            if my_folder(path) and path != Path(__file__).resolve().parent:
                yield path, "help files of the menu"
        # /tmp was used up to version 1.6.2.
        for path in sorted([*self.temporary.glob("tmp.*"), *cache.glob("iso-daw-builder.??????")]):
            inside = names(path) if my_folder(path) else set()
            if inside and inside <= MINE and inside & {"payload", "profile.json"}:
                yield path, "copy made by an update that stopped"
            elif inside == {"project"} and my_folder(path / "project/.git") and (
                    (path / "project/nixdaw").is_dir() or b"nix-daw-os" in self.git_config(path / "project").lower()):
                yield path, "download that stopped"
        for path in sorted(self.temporary.glob("nixdaw-test-*")):
            if my_folder(path):
                yield path, "boot test that stopped"
        for path in sorted(self.target.parent.glob(self.target.name + ".new.*")):
            if my_folder(path):
                yield path, "new version that was not installed"

    @staticmethod
    def git_config(clone):
        try:
            return (clone / ".git/config").read_bytes()
        except OSError:
            return b""

    def halves(self):
        """Files of the builder that were never finished."""
        for path in sorted(self.studio.glob("upload-*")):
            yield path, "upload that stopped"
        for folder in (self.target, self.target / "payload", self.target / "payload/plugins", self.target / "payload/icons", self.target / "branding", self.target / "profiles"):
            for path in sorted(folder.glob(".studio-*")):
                if path.is_file() or path.is_dir() and not path.is_symlink():
                    yield path, "file that was not finished" if path.is_file() else "folder that was not finished"
        candidate = self.studio / "candidate"
        if candidate.is_dir() and not (candidate / "candidate.json").is_file():
            yield candidate, "try of newer packages that stopped"
        folders, isos = self.exports()
        for folder in folders:
            # Browsers use .part too, so only names of ISO files that this builder makes.
            for path in sorted(folder / f"{iso}.part" for iso in isos):
                if path.is_file() and not path.is_symlink():
                    yield path, "ISO that was not copied completely"

    def exports(self):
        """The folders that ISO files went to, and the names of those files."""
        folders, isos = {self.target / "dist"}, {p.name for p in (self.target / "result-iso/iso").glob("*.iso")}
        for path in (self.studio / "history").glob("*/entry.json"):
            try:
                entry = json.loads(path.read_text())
                folder, iso = entry.get("folder"), entry.get("details", {}).get("iso")
            except (OSError, ValueError, AttributeError):
                continue
            if folder:
                folders.add(Path(folder))
            if iso and iso == os.path.basename(iso):
                isos.add(iso)
        return sorted(folders), isos

    def unused(self):
        """Installers and VST folders in the builder's folder that are not in the settings, so not on the next ISO."""
        there = [p for p in (self.target / "payload").glob("*") if p.suffix.lower() in (".exe", ".msi")]
        there += (self.target / "payload/plugins").glob("*")
        there += (self.target / "payload/icons").glob("*.zip")
        listed = self.listed()
        return [p for p in sorted(there) if (p.is_file() or p.is_dir() and p.parent.name == "plugins") and not p.is_symlink() and not p.name.startswith(".")
                and str(p.relative_to(self.target)) not in listed]

    def old_folders(self):
        """Folders that the installer put aside. They can hold the only copy of something."""
        name = self.target.name
        kinds = {"-old-*": "put aside by the installer", ".removing.??????": "removal that stopped",
                 "-settings": "kept when the builder was removed", "-settings-*": "kept when the builder was removed"}
        return [(p, what) for end, what in kinds.items() for p in sorted(self.target.parent.glob(name + end)) if my_folder(p)]

    def waiting(self):
        """Settings and plug-ins that an update was moving when it was cut off. install.sh puts them back."""
        return [p for p in sorted(self.target.parent.glob(self.target.name + ".kept.??????")) if my_folder(p) and names(p)]


def ask(question, word=None):
    """From the terminal itself, because standard input and output may be a pipe. No terminal means no."""
    try:
        with open("/dev/tty", "r+b", buffering=0) as terminal:
            terminal.write(f"{question} [{'type ' + word if word else 'y/N'}] ".encode())
            answer = b""
            while not answer.endswith(b"\n"):
                more = terminal.read(1)
                if not more:
                    return False
                answer += more
    except OSError:
        return False
    answer = answer.decode(errors="replace").strip()
    return answer == word if word else answer[:1].lower() in ("y", "j")


def remove(path):
    """Returns the disk space that came free."""
    before = size(path)
    try:
        if path.is_dir() and not path.is_symlink():
            for base, folders, _ in os.walk(path):  # without write permission their files cannot go
                for folder in [base, *(os.path.join(base, name) for name in folders)]:
                    if not os.path.islink(folder):
                        os.chmod(folder, os.stat(folder).st_mode | 0o700)
            shutil.rmtree(path)
        else:
            path.unlink()
    except OSError as error:
        print(f"  Could not delete {path}: {error.strerror}", flush=True)
    return max(0, before - size(path))


def show(title, items):
    print(f"\n{title}")
    for path, what in items[:20]:
        print(f"  {words(size(path)):>16}  {path}" + (f"  ({what})" if what else ""))
    if len(items) > 20:
        print(f"  {'':>16}  and {len(items) - 20} more")
    print(f"  {words(sum(size(path) for path, _ in items)):>16}  together", flush=True)


def keep_settings(builder, folder):
    """An older profile.json is small, and can be the only one with someone's own settings."""
    saved = builder.studio / f"settings-found-{datetime.datetime.now():%Y%m%d-%H%M%S-%f}.json"
    saved.parent.mkdir(exist_ok=True)
    shutil.copy(folder / "profile.json", saved)
    print(f"  The other settings in it are kept in {saved}")


def have_nix():
    for profile in ("/nix/var/nix/profiles/default/bin", str(Path.home() / ".nix-profile/bin")):
        os.environ["PATH"] += os.pathsep + profile
    return bool(shutil.which("nix"))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--target", type=Path, default=Path.home() / "iso-daw-builder")
    parser.add_argument("--list", action="store_true")
    parser.add_argument("--yes", action="store_true")
    parser.add_argument("--unused", action="store_true")
    parser.add_argument("--nix", action="store_true")
    options = parser.parse_args()
    if (options.unused or options.nix) and not options.yes:
        parser.error("--unused and --nix go together with --yes")
    target = Path(os.path.abspath(options.target))
    builder = Builder(target, Path(tempfile.gettempdir()))
    if working():
        print("Stopped: the builder, an installation or a build is running. Close it first.", file=sys.stderr)
        return 1

    def may(question, option=True, word=None):
        if options.list:
            return False
        return option if options.yes else ask(question, word)

    freed, found = 0, False
    print(f"Looking for leftovers of the builder in {target}")
    waiting = builder.waiting()
    if waiting:
        print("An update was cut off while your settings and installers were being moved. They are safe in "
              f"{waiting[0]}.\nChoose Install or repair first: it puts them back. Nothing was deleted.")
        return 1

    # 1. Temporary files. A folder with something that the builder does not have is not just temporary.
    safe, unique = [], []
    for path, what in builder.leftovers():
        only = builder.only_here(path)
        if not only or only == ["profile.json"] and builder.complete:
            safe.append((path, what, bool(only)))
        else:
            unique.append((path, what, only))
    halves = [(path, what, False) for path, what in builder.halves()]
    if safe or halves:
        found = True
        show("Temporary files. The builder does not need them:", [(path, what) for path, what, _ in safe + halves])
        if may("Delete these temporary files?"):
            for path, _, settings in safe + halves:
                if settings:
                    keep_settings(builder, path)
                freed += remove(path)

    # 2. Leftovers with files that are nowhere else: never without a question.
    unique += [(path, what, builder.only_here(path)) for path, what in builder.old_folders()]
    for path, what, only in unique:
        found = True
        show("An older folder:", [(path, what)])
        if only:
            print(f"  {len(only)} files in it differ from the builder's or are not in it: {', '.join(only[:8])}{' ...' if len(only) > 8 else ''}")
        if not builder.complete:
            print("  It stays, because the builder is not complete. Choose Install or repair first.")
        elif options.yes:
            print("  It stays. Run this without --yes to decide.")
        elif may("Delete this folder for good?", word="DELETE" if only else None):
            freed += remove(path)

    # 3. Installers from earlier ISOs
    if builder.profile is None:
        if builder.target.exists():
            print("\nThe settings (profile.json) are missing or damaged, so unused installers cannot be recognised. They stay.")
    else:
        unused = [(path, "") for path in builder.unused()]
        if unused:
            found = True
            show("Installers and VST folders that are not in your settings, so they do not go on the next ISO:", unused)
            print("  Going back to older settings in the history can need them.")
            lost = not builder.profile.get("plugins") and not builder.profile.get("pluginFolders") and any(p.parent.name == "plugins" for p, _ in unused)
            if lost:
                print("  Your settings have no plug-in at all. If that is not right, the settings were lost: keep these files.")
            if lost and options.yes:
                print("  They stay. Run this without --yes to decide.")
            elif may("Delete these for good?", options.unused, "DELETE" if lost else None):
                freed += sum(remove(path) for path, _ in unused)

    # 4. The Nix store. It can hold the last copy of a plug-in installer.
    if have_nix() and not options.list:
        missing = builder.missing() if builder.profile is not None else None
        if missing is None or missing:
            print("\nOld builds in the Nix store stay: they can hold the only copy of your installers, because "
                  + ("the settings are missing." if missing is None else f"{len(missing)} of them are not in the builder's folder."))
        elif not options.yes or options.nix:
            print("\nOld builds in the Nix store often take the most space. After deleting them, the next export downloads about 5 GB again.")
            if may("Delete old builds?", options.nix):
                before = shutil.disk_usage("/nix/store").free if Path("/nix/store").is_dir() else 0
                if subprocess.run([*NIX, "store", "gc"]).returncode != 0:
                    print("  Nix could not clean up. The lines above say why.")
                elif before:
                    freed += max(0, shutil.disk_usage("/nix/store").free - before)

    if not found:
        print("\nThere are no leftovers.")
    print(f"\n{'Nothing was deleted.' if not freed else words(freed) + ' freed.'}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit("\nStopped.")
