#!/usr/bin/env python3
"""DAW-OS Studio: edit the operating system and export a bootable ISO.

A local web page over profile.json, branding/ and payload/. It keeps its own notes in
.studio/ and never edits a .nix file.
Start it with scripts/studio.sh and open the address it prints.
"""
import argparse
import collections
import datetime
import hashlib
import hmac
import io
import json
import os
import re
import secrets
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
import zipfile
import zoneinfo
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.append(str(HERE.parents[1] / "pkgs" / "plugin-installer"))
import kinds  # noqa: E402  the same look at installers as on DAW-OS itself
sys.path.insert(0, str(HERE))
import builder  # noqa: E402
import building  # noqa: E402
import compat  # noqa: E402
import custom  # noqa: E402
import folders  # noqa: E402
import history  # noqa: E402
import icons  # noqa: E402
import packages  # noqa: E402
import pipeline  # noqa: E402
import profiles  # noqa: E402
import rules  # noqa: E402
import share  # noqa: E402
from rules import Refused  # noqa: E402

LIMIT = 10 * 1024 * 1024  # largest picture or request
BIG = 1024 * 1024 * 1024  # largest program or settings zip
PLUGIN = 16 * BIG  # largest plug-in installer: sample libraries can be big
SPARE = 200 * 1024 * 1024  # disk space an upload must leave free
ZONES = zoneinfo.available_timezones()  # empty on a system without the time zone files
SUPPORT_ENDS = {"26.11": "2027-06-30"}

DEFAULTS = rules.BRANDING
MSI = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
ASSETS = {"logo": ("png", "svg"), "wallpaper": ("png", "jpg"), "bootImage": ("png", "jpg")}
TYPES = {"png": "image/png", "jpg": "image/jpeg", "svg": "image/svg+xml"}
# Names the page's first fields had before every setting got its path as a name.
SHORT = {"theme.accent": "accent", "theme.mode": "mode", "name": "computerName"}


def field(path):
    return SHORT.get(path) or (path.removeprefix("branding.") if path.startswith("branding.") else path)


def validate_branding(branding):
    return {field(path): message for path, message in rules.validate({"branding": branding}).items()}


def sniff(data):
    """The kind of picture, judged by its content and not its name."""
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if data.startswith(b"\xff\xd8\xff"):
        return "jpg"
    start = data[:4096].lstrip(b"\xef\xbb\xbf \t\r\n")
    if start.startswith((b"<?xml", b"<svg", b"<!--")) and b"<svg" in start:
        return "svg"
    return None


def write_atomically(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, temporary = tempfile.mkstemp(dir=path.parent, prefix=".studio-")
    try:
        with os.fdopen(handle, "wb") as out:
            out.write(data)
        os.chmod(temporary, 0o644)
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


class Project:
    def __init__(self, root):
        self.root = Path(root)
        self.profile = self.root / "profile.json"
        self.lock = threading.RLock()
        self.checksums = {}
        self.kinds = {}
        self.inside = {}
        self.icon_samples = {}

    def read(self):
        data = json.loads(self.profile.read_text())
        return rules.complete(data)

    def _write(self, data, chosen=None):
        """Save the settings, after what cannot work in them is switched off. `chosen`: what the person chose last.
        Without it, that is the difference with the settings of now."""
        if chosen is None:
            chosen = compat.latest(json.loads(self.profile.read_text()), data)
        known = self.switched()
        data, notices = compat.settle(self.root, data, chosen, known["kept"])
        write_atomically(self.profile, (json.dumps(data, indent=2, ensure_ascii=False) + "\n").encode())
        self._remember(known, notices)
        builder.keep_copy(self.root)

    def _switched(self):
        return self.root / ".studio" / "switched.json"

    def switched(self):
        """What the builder switched off, for the page, and what the person put back since."""
        try:
            known = json.loads(self._switched().read_text())
            return {"notices": list(known["notices"]), "kept": list(known["kept"])}
        except (OSError, ValueError, KeyError, TypeError):
            return {"notices": [], "kept": []}

    def _remember(self, known, more=()):
        # A clash that is gone is no longer one the person wanted: when it comes back, the builder helps again.
        # The ones about packages only NixOS can see, so those stay.
        there = {one["id"]: one["level"] for one in compat.quick(self.root)}
        # What is still open after this was put to the person as a question, and stays one.
        kept = [name for name in dict.fromkeys([*known["kept"], *(name for name, level in there.items() if level != "advice")]) if name in there or name.startswith(("package-", "driver-"))]
        new = {one["id"] for one in more}
        now = {"notices": [one for one in known["notices"] if one["id"] not in new] + list(more), "kept": kept}
        if now != self.switched():
            write_atomically(self._switched(), json.dumps(now, indent=2, ensure_ascii=False).encode())

    def settle(self, found=None):
        """The same check for settings that are here already, such as just before a build. Returns the notices.
        `found`: what NixOS said about the packages, from `compat.deep`."""
        with self.lock:
            known, data = self.switched(), json.loads(self.profile.read_text())
            if rules.values(data):
                return []
            done, notices = compat.settle(self.root, data, (), known["kept"], found)
            if notices:
                write_atomically(self.profile, (json.dumps(done, indent=2, ensure_ascii=False) + "\n").encode())
                self._remember(known, notices)
                builder.keep_copy(self.root)
            return notices

    def asks(self, target):
        """Is there a question on the page that has to be answered before this is made?"""
        open_, here = ({one["id"] for one in compat.quick(self.root, target=to) if one["level"] != "advice"} for to in (target, "iso"))
        return bool(open_ & here)

    def undo(self, name):
        """Put back what the builder switched off. From then on it asks about this clash."""
        with self.lock:
            known = self.switched()
            one = next((one for one in known["notices"] if one["id"] == name), None)
            if not one:
                raise Refused({"undo": "this was put back already"})
            known = {"notices": [other for other in known["notices"] if other["id"] != name], "kept": [*known["kept"], name]}
            data = compat.apply(json.loads(self.profile.read_text()), one["undo"])
            write_atomically(self._switched(), json.dumps(known, indent=2, ensure_ascii=False).encode())
            self._write(data, ())

    def seen(self, name):
        with self.lock:
            known = self.switched()
            self._remember({**known, "notices": [one for one in known["notices"] if one["id"] != name]})

    def look(self, changes):
        """What would saving these changes switch off, and what would it ask? Nothing is written."""
        if not isinstance(changes, dict):
            raise Refused({"request": "a group of settings"})
        old = json.loads(self.profile.read_text())
        data = rules.merge(old, {key: value for key, value in changes.items() if key in rules.DEFAULTS})
        if rules.values(data):
            return {"switched": [], "found": compat.quick(self.root)}
        done, notices = compat.settle(self.root, data, compat.latest(old, data), self.switched()["kept"])
        return {"switched": notices, "found": compat.quick(self.root, done)}

    def save(self, changes):
        """Merge the changes into the profile. One wrong value and nothing is saved."""
        if not isinstance(changes, dict):
            raise Refused({"request": "a group of settings"})
        errors = {key: "this tool does not edit that" for key in changes if key not in rules.DEFAULTS or key in ("schema", "apps", "plugins", "pluginFolders")}
        with self.lock:
            data = rules.merge(json.loads(self.profile.read_text()), changes)
            errors.update({field(path): message for path, message in rules.values(data).items()})
            zone = data.get("locale", {}).get("timeZone")
            if changes.get("customModule") and "customModule" not in errors and custom.problem(self.root):
                errors["customModule"] = custom.problem(self.root)
            if zone and "locale" in changes and "locale.timeZone" not in errors and ZONES and zone not in ZONES:
                errors["locale.timeZone"] = "there is no such time zone"
            if errors:
                raise Refused(errors)
            self._write(data)

    def add_app(self, name, file, source, size):
        """Put an uploaded program (a temporary file) in payload/ and in the Start menu."""
        with self.lock:
            data = json.loads(self.profile.read_text())
            others = [app for app in data.get("apps", []) if app["file"] != file]
            data["apps"] = others + [{"name": name, "file": file}]
            problem = rules.apps(data["apps"])
            if problem:
                raise Refused({"app": problem})
            with open(source, "rb") as start:
                if start.read(2) != b"MZ":
                    raise Refused({"app": "this is not a Windows program (.exe)"})
            folder = self.root / "payload"
            folder.mkdir(exist_ok=True)
            os.chmod(source, 0o644)
            os.replace(source, folder / file)
            self._write(data)

    def remove_app(self, file):
        with self.lock:
            data = json.loads(self.profile.read_text())
            if file not in [app["file"] for app in data.get("apps", [])]:
                raise Refused({"app": "no such program"})
            data["apps"] = [app for app in data["apps"] if app["file"] != file]
            self._write(data)
            (self.root / "payload" / file).unlink(missing_ok=True)

    def add_file(self, file, source):
        """Put an uploaded file (a temporary one) in payload/files/, for the folder "Files" on the stick."""
        with self.lock:
            data = json.loads(self.profile.read_text())
            others = [name for name in data.get("iso", {}).get("files", []) if name != file]
            problem = rules.files([*others, file])
            if problem:
                raise Refused({"file": problem})
            folder = self.root / "payload" / "files"
            folder.mkdir(parents=True, exist_ok=True)
            os.chmod(source, 0o644)
            os.replace(source, folder / file)
            data.setdefault("iso", {})["files"] = [*others, file]
            self._write(data)

    def remove_file(self, file):
        with self.lock:
            data = json.loads(self.profile.read_text())
            names = data.get("iso", {}).get("files", [])
            if file not in names:
                raise Refused({"file": "no such file"})
            data["iso"]["files"] = [name for name in names if name != file]
            self._write(data)
            (self.root / "payload" / "files" / file).unlink(missing_ok=True)

    def files(self):
        folder = self.root / "payload" / "files"
        names = json.loads(self.profile.read_text()).get("iso", {}).get("files", [])
        return [{"file": name, "bytes": (folder / name).stat().st_size if (folder / name).is_file() else None} for name in names if isinstance(name, str)]

    def apps(self):
        """The programs with their size and SHA-256. The checksum is kept until the file changes."""
        found = []
        for app in json.loads(self.profile.read_text()).get("apps", []):
            path = self.root / "payload" / app["file"]
            entry = {**app, "present": path.is_file()}
            if entry["present"]:
                stat = path.stat()
                key = (str(path), stat.st_size, stat.st_mtime_ns)
                if key not in self.checksums:
                    digest = hashlib.sha256()
                    with open(path, "rb") as file:
                        while chunk := file.read(1 << 20):
                            digest.update(chunk)
                    self.checksums[key] = digest.hexdigest()
                entry.update(bytes=stat.st_size, sha256=self.checksums[key])
            found.append(entry)
        return found

    def add_plugin(self, name, file, source, sha256):
        """Put an uploaded plug-in installer in payload/plugins/, which git ignores.

        Returns the file name it got, or None when the same file was there already."""
        with self.lock:
            data = json.loads(self.profile.read_text())
            plugins = data.get("plugins", [])
            folder = self.root / "payload" / "plugins"
            same = [p for p in plugins if p["sha256"] == sha256]
            if same and (folder / same[0]["file"]).is_file():
                return None
            taken = {p["file"].lower() for p in plugins if p not in same}
            stem, dot, ending = file.rpartition(".")
            number, wanted = 2, file
            while wanted.lower() in taken:  # every maker calls it setup.exe
                wanted, number = f"{stem}-{number}{dot}{ending}", number + 1
            entry = {**(same[0] if same else {}), "name": name, "file": wanted, "sha256": sha256}
            problem = rules.plugins([p for p in plugins if p not in same] + [entry])
            if problem:
                raise Refused({"plugin": problem})
            with open(source, "rb") as start:
                magic = start.read(8)
            if magic != MSI if wanted.lower().endswith(".msi") else magic[:2] != b"MZ":
                raise Refused({"plugin": "this is not a Windows installer (.exe or .msi)"})
            folder.mkdir(parents=True, exist_ok=True)
            os.chmod(source, 0o644)
            os.replace(source, folder / wanted)
            data["plugins"] = [p for p in plugins if p not in same] + [entry]
            self._write(data)
            return wanted

    def remove_plugins(self, files):
        with self.lock:
            data = json.loads(self.profile.read_text())
            plugins = data.get("plugins", [])
            if not isinstance(files, list) or not files or not all(f in [p["file"] for p in plugins] for f in files):
                raise Refused({"plugin": "no such installer"})
            data["plugins"] = [p for p in plugins if p["file"] not in files]
            self._write(data)
            for file in files:
                (self.root / "payload" / "plugins" / file).unlink(missing_ok=True)

    def change_plugins(self, files, values):
        """The same settings for one or many installers. Values as usual are left out of the profile."""
        usual = {"firstStart": False, "target": "linux", "switches": ""}
        if not isinstance(values, dict) or not values or not set(values) <= set(usual):
            raise Refused({"plugin": "nothing to change"})
        with self.lock:
            data = json.loads(self.profile.read_text())
            plugins = data.get("plugins", [])
            if not isinstance(files, list) or not files or not all(f in [p["file"] for p in plugins] for f in files):
                raise Refused({"plugin": "no such installer"})
            changed = [{**p, **values} if p["file"] in files else p for p in plugins]
            problem = rules.plugins(changed)
            if problem:
                raise Refused({"plugin": problem})
            data["plugins"] = [{k: v for k, v in p.items() if k not in usual or v != usual[k]} for p in changed]
            self._write(data)

    def add_folder(self, name, upload):
        """Put an uploaded VST folder in payload/plugins/. Returns what was in it, and the name it got (None: nothing for DAW-OS in it)."""
        with self.lock:
            data = json.loads(self.profile.read_text())
            known = data.get("pluginFolders", [])
            parent = self.root / "payload" / "plugins"
            words = " ".join(re.sub(r"[^A-Za-z0-9 ._+()-]+", " ", name).split())
            words = re.sub(r"^[^A-Za-z0-9]+", "", words)[:70].strip() or "Plug-ins"
            slug = re.sub(r"\.(exe|msi|json)$", "", re.sub(r"[^A-Za-z0-9._-]+", "-", words), flags=re.I).strip("-.") or "plug-ins"
            made, found = folders.unpack(upload, parent)
            try:
                told = {"folder": None, "already": False, "plugins": len(found["plugins"]), "skipped": found["skipped"][:200],
                        "skippedCount": len(found["skipped"]), "installers": found["installers"][:500]}
                if made is None:
                    return told
                sha256 = folders.sha256(made)
                same = [p for p in known if p["sha256"] == sha256]
                if same and (parent / same[0]["file"]).is_dir():
                    return {**told, "folder": same[0]["file"], "already": True}
                rest = [p for p in known if p not in same]
                taken = {p["file"].lower() for p in rest} | {p.name.lower() for p in parent.iterdir()}
                title, file, number = words, slug, 2
                while file.lower() in taken:
                    title, file, number = f"{words} {number}", f"{slug}-{number}", number + 1
                entry = {**(same[0] if same else {}), "name": title, "file": file, "sha256": sha256,
                         "linux": folders.count(found, "linux"), "windows": folders.count(found, "windows")}
                problem = rules.plugin_folders([*rest, entry])
                if problem:
                    raise Refused({"folder": problem})
                os.replace(made, parent / file)
                data["pluginFolders"] = [*rest, entry]
                self._write(data)
                return {**told, "folder": file}
            finally:
                if made is not None and made.exists():
                    shutil.rmtree(made)

    def named_folders(self, files):
        data = json.loads(self.profile.read_text())
        known = data.get("pluginFolders", [])
        if not isinstance(files, list) or not files or not all(f in [p["file"] for p in known] for f in files):
            raise Refused({"folder": "no such folder"})
        return data, known

    def remove_folders(self, files):
        with self.lock:
            data, known = self.named_folders(files)
            data["pluginFolders"] = [p for p in known if p["file"] not in files]
            self._write(data)
            for file in files:
                shutil.rmtree(self.root / "payload" / "plugins" / file, ignore_errors=True)

    def change_folders(self, files, target):
        """For which programs the Windows plug-ins of these folders are."""
        with self.lock:
            data, known = self.named_folders(files)
            changed = [{**{k: v for k, v in p.items() if k != "target"}, **({} if target == "linux" else {"target": target})} if p["file"] in files else p for p in known]
            problem = rules.plugin_folders(changed)
            if problem:
                raise Refused({"folder": problem})
            data["pluginFolders"] = changed
            self._write(data)

    def folders(self):
        """The VST folders with what is in them. A folder does not change after the upload, so it is read once."""
        found = []
        for entry in json.loads(self.profile.read_text()).get("pluginFolders", []):
            path = self.root / "payload" / "plugins" / entry["file"]
            present = path.is_dir()
            if present and entry["sha256"] not in self.inside:
                self.inside[entry["sha256"]] = {"bytes": folders.size(path), "plugins": [
                    {key: plugin[key] for key in ("name", "format", "systems")} for plugin in folders.ready.look(path)["plugins"]]}
            found.append({"target": "linux", **entry, "present": present, **(self.inside[entry["sha256"]] if present else {"bytes": 0, "plugins": []})})
        return found

    def plugins(self):
        found = []
        for plugin in json.loads(self.profile.read_text()).get("plugins", []):
            path = self.root / "payload" / "plugins" / plugin["file"]
            present = path.is_file()
            entry = {"firstStart": False, "target": "linux", "switches": "", **plugin, "present": present, "bytes": 0, "kind": "", "silent": None}
            if present:
                stat = path.stat()
                key = (str(path), stat.st_size, stat.st_mtime_ns)
                if key not in self.kinds:
                    self.kinds[key] = kinds.kind(path) or "other"
                sort = self.kinds[key]
                entry.update(bytes=stat.st_size, kind=kinds.WORDS[sort], silent=kinds.silent(sort))
            found.append(entry)
        return found

    def add_icons(self, name, source):
        """Check and tidy a zip with icons, and use it. Returns what was in it."""
        with self.lock:
            data = json.loads(self.profile.read_text())
            dark = rules.complete(data)["theme"]["mode"] == "dark"
            packed, names, facts = icons.tidy(source, name, dark)
            folder = self.root / "payload" / "icons"
            folder.mkdir(parents=True, exist_ok=True)
            write_atomically(folder / "icons.zip", packed)
            wanted = [n for n in names if ("dark" in n.lower()) == dark and "light" not in n.lower()] or names
            data["icons"] = {"set": "import", "theme": min(wanted, key=len), "sha256": hashlib.sha256(packed).hexdigest()}
            self._write(data)
            return {**facts, "themes": names, "theme": data["icons"]["theme"]}

    def icon_file(self, kind):
        return self.root / "payload/icons/icons.zip" if kind == "import" else HERE.parents[1] / f"pkgs/icons/{kind}.zip"

    def icons(self):
        """The themes in the imported zip."""
        try:
            with zipfile.ZipFile(self.icon_file("import")) as archive:
                return {"imported": sorted(n.split("/")[0] for n in archive.namelist() if n.count("/") == 1 and n.endswith("/index.theme"))}
        except (OSError, zipfile.BadZipFile):
            return {"imported": []}

    def samples(self, kind, theme):
        file = self.icon_file(kind)
        if kind not in ("daw-os", "daw-os-glass", "import") or not file.is_file():
            return {}
        key = (kind, theme, file.stat().st_mtime_ns, file.stat().st_size)
        if key not in self.icon_samples:
            found = icons.samples(file, theme)
            if kind == "import":  # what is not in it comes from the DAW-OS set
                usual = "daw-os-glass-dark" if self.read()["theme"]["mode"] == "dark" else "daw-os-glass"
                found = {**icons.samples(self.icon_file("daw-os-glass"), usual), **found}
            self.icon_samples = {**dict(list(self.icon_samples.items())[-5:]), key: found}
        return self.icon_samples[key]

    def load(self, source):
        """Replace the settings by those in a zip. The old ones go into the history."""
        with self.lock:
            history.add(self.root, "before import", {})
            # A settings zip has no plug-in installers or VST folders in it, so the ones here stay.
            now = json.loads(self.profile.read_text())
            self._write({**share.unpack(self.root, source, sniff), **{key: now[key] for key in ("plugins", "pluginFolders") if now.get(key)}}, ())

    def set_custom(self, data):
        """Your own NixOS settings. Without a text they are off."""
        text = custom.checked(data)
        with self.lock:
            custom.write(self.root, text)
            profile = json.loads(self.profile.read_text())
            if not text.strip() and profile.get("customModule"):
                profile["customModule"] = ""
            self._write(profile)

    def allow_custom(self, seen):
        with self.lock:
            custom.allow(self.root, seen)

    def use_profile(self, name):
        with self.lock:
            self._write(profiles.use(self.root, name), ())

    def restore(self, name):
        with self.lock:
            history.restore(self.root, name)
            self.settle()

    def reset(self):
        with self.lock:
            self._write(profiles.reset(self.root), ())

    def repair(self, changes):
        """The changes of a fix in compat.py. The settings of now go into the history first."""
        with self.lock:
            data = compat.apply(json.loads(self.profile.read_text()), changes)
            errors = rules.values(data)
            if errors:
                raise Refused({field(path): message for path, message in errors.items()})
            history.add(self.root, "before repair", {})
            self._write(data)

    def warnings(self):
        profile = json.loads(self.profile.read_text())
        listed = {app["file"] for app in profile.get("apps", [])}
        folder = self.root / "payload"
        there = {p.name for p in folder.iterdir() if p.suffix.lower() == ".exe"} if folder.is_dir() else set()
        # What is in the settings but missing as a file is in compat.py, with a repair.
        found = [f"{name} is in payload/ but not in the list, so it is not on the image." for name in sorted(there - listed)]
        if custom.from_others(self.root):
            found.append("The own NixOS settings of someone else came with a settings file. They are off until you read and allow them, on the page Expert.")
        plugins = self.plugins()
        found += [f"{p['name']} cannot install by itself: its silent switches are not known. Type them on the page Windows programs, "
                  "or start it from Install Windows plug-ins on DAW-OS."
                  for p in plugins if p["firstStart"] and p["present"] and not p["switches"] and p["silent"] is None]
        ends = SUPPORT_ENDS.get(".".join(packages.locked(self.root).get("name", "").removeprefix("nixos-").split(".")[:2]))
        if ends:
            days = (datetime.date.fromisoformat(ends) - datetime.date.today()).days
            if days < 60:
                found.append(f"Security updates for this NixOS release {'end' if days >= 0 else 'ended'} on {ends}. Move to the next release.")
        if profile.get("audio", {}).get("server") == "jack2":
            found.append("With jack2 only JACK programs have sound: no browser, no system sounds.")
        chosen = rules.complete(profile)
        if rules.nvidia(chosen) or any(rules.nvidia(chosen, entry) for entry in rules.menu(chosen)):
            found.append("NVIDIA's own driver is on this ISO. Do not give the ISO to other people: read NVIDIA's licence first. "
                         "The start test cannot try that driver, so start the ISO once on a PC with such a card.")
        return found

    def _set_key(self, kind, value):
        data = json.loads(self.profile.read_text())
        data["branding"] = {**DEFAULTS, **data.get("branding", {}), kind: value}
        self._write(data)

    def set_asset(self, kind, data):
        if kind not in ASSETS:
            raise Refused({"kind": "logo, wallpaper or bootImage"})
        found = sniff(data)
        if found not in ASSETS[kind]:
            raise Refused({kind: "use a " + " or ".join(ASSETS[kind]).upper() + " picture"})
        with self.lock:
            folder = self.root / "branding"
            write_atomically(folder / f"{kind}.{found}", data)
            for other in ASSETS[kind]:
                if other != found:
                    (folder / f"{kind}.{other}").unlink(missing_ok=True)
            self._set_key(kind, f"{kind}.{found}")

    def remove_asset(self, kind):
        if kind not in ASSETS:
            raise Refused({"kind": "logo, wallpaper or bootImage"})
        with self.lock:
            for ext in ASSETS[kind]:
                (self.root / "branding" / f"{kind}.{ext}").unlink(missing_ok=True)
            self._set_key(kind, "")

    def asset(self, kind):
        if kind not in ASSETS:
            return None
        name = self.read()["branding"].get(kind, "")
        if not name or rules.RULES[f"branding.{kind}"](name):
            return None
        path = self.root / "branding" / name
        return path if path.is_file() else None

    def track(self):
        """A flake only sees files git knows about."""
        inside = subprocess.run(["git", "-C", str(self.root), "rev-parse"], capture_output=True)
        if inside.returncode != 0:
            return
        paths = [p for p in ("profile.json", "payload", "branding") if (self.root / p).exists()]
        subprocess.run(["git", "-C", str(self.root), "add", "-A", "--", *paths], capture_output=True)


class Job:
    """One build or check at a time, run as an argument list, never through a shell."""

    def __init__(self, root):
        self.root = root
        self.lock = threading.Lock()
        self.process = None
        self.kind = self.out = None
        self.code = None
        self.cancelled, self.started = False, None
        self.log = collections.deque(maxlen=400)
        self.steps, self.outcome, self.progress = [], {}, None
        self.ended = lambda: None  # the server's own work after a job

    def running(self):
        return self.process is not None and self.code is None

    def start(self, kind, argv, out=None):
        with self.lock:
            if self.running():
                return False
            self.kind, self.out, self.code, self.cancelled = kind, out, None, False
            self.log.clear()
            self.steps, self.outcome, self.progress, self.started = [], {}, None, time.time()
            try:
                self.process = subprocess.Popen(
                    argv, cwd=self.root, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                    text=True, errors="replace", start_new_session=True,
                )
            except OSError as error:
                self.process = None
                self.log.append(f"could not start {argv[0]}: {error}")
                self.code = 127
                return True
            threading.Thread(target=self._follow, args=(self.process,), daemon=True).start()
            return True

    def _follow(self, process):
        with process.stdout:
            for line in process.stdout:
                if line.startswith("::"):
                    self._progress(line[2:])
                else:
                    self.log.append(line.rstrip("\n"))
        code = process.wait()
        try:
            if code == pipeline.CONFLICT:
                self.ended()
        finally:
            self.code = code

    def _progress(self, line):
        """A line from pipeline.py: the state of a step, or part of the outcome."""
        try:
            message = json.loads(line)
        except ValueError:
            return
        if "progress" in message:
            self.progress = message["progress"]
            return
        if "step" not in message:
            self.outcome.update(message)
            return
        for known in self.steps:
            if known["step"] == message["step"]:
                known.update(message)
                return
        self.steps.append(message)

    def repaired(self, ids):
        """These findings are solved, so the page does not show them any more."""
        with self.lock:
            if "compat" in self.outcome:
                self.outcome["compat"] = [one for one in self.outcome["compat"] if one["id"] not in ids]

    def cancel(self):
        with self.lock:
            if self.running():
                self.cancelled = True
                try:
                    os.killpg(self.process.pid, signal.SIGTERM)
                except ProcessLookupError:
                    pass

    def state(self):
        return {
            "running": self.running(), "kind": self.kind, "out": self.out,
            "code": self.code, "cancelled": self.cancelled, "log": "\n".join(list(self.log)),
            "steps": [dict(s) for s in self.steps], "outcome": dict(self.outcome), "progress": self.progress, "started": self.started,
        }


def default_out(root, users=Path("/mnt/c/Users")):
    """The Windows Downloads folder when running in WSL with one Windows user, else dist/."""
    found = []
    if users.is_dir():
        skip = {"Public", "Default", "Default User", "All Users"}
        found = [u / "Downloads" for u in users.iterdir() if u.name not in skip and (u / "Downloads").is_dir()]
    return str(found[0]) if len(found) == 1 else str(Path(root) / "dist")


class Handler(BaseHTTPRequestHandler):
    server_version = "daw-os-studio"

    def log_message(self, *args):
        pass  # the address holds the token; keep it out of logs

    def answer(self, status, body=b"", kind="application/json", extra=()):
        if isinstance(body, (dict, list)):
            body = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        for name, value in extra:
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def allowed(self):
        """Only this machine, only this page: stops other web sites from driving the tool."""
        port = self.server.server_address[1]
        hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
        origin = self.headers.get("Origin")
        if self.headers.get("Host") not in hosts:
            return False
        if origin is not None and origin not in {f"http://{h}" for h in hosts}:
            return False
        query = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
        given = self.headers.get("X-Studio-Token") or query.get("token", [""])[0]
        return hmac.compare_digest(given.encode(), self.server.token.encode())

    def body(self):
        length = int(self.headers.get("Content-Length") or 0)
        if length > LIMIT:
            return None
        return self.rfile.read(length)

    def big_body(self, most):
        """Write a large upload straight to a file. Returns its path and SHA-256, or None when too large."""
        length = int(self.headers.get("Content-Length") or 0)
        if length > most:
            return None, None
        folder = self.server.project.root / ".studio"
        folder.mkdir(exist_ok=True)
        if pipeline.free(folder) < length + SPARE:
            self.close_connection = True
            raise Refused({"file": "there is not enough free disk space for it"})
        digest = hashlib.sha256()
        handle, name = tempfile.mkstemp(dir=folder, prefix="upload-")
        try:
            with os.fdopen(handle, "wb") as out:
                while length:
                    chunk = self.rfile.read(min(length, 1 << 20))
                    if not chunk:
                        raise ValueError("the upload stopped half way")
                    out.write(chunk)
                    digest.update(chunk)
                    length -= len(chunk)
        except BaseException:
            os.unlink(name)
            raise
        return name, digest.hexdigest()

    def upload(self, path, query):
        most = PLUGIN if path in ("/api/plugins", "/api/folders") else BIG
        name, sha256 = self.big_body(most)
        if name is None:
            self.close_connection = True
            return self.answer(413, {"errors": {"file": f"larger than {most // BIG} GB"}})
        try:
            if path == "/api/payload":
                self.server.project.add_app(query.get("name", [""])[0], query.get("file", [""])[0], name, os.path.getsize(name))
            elif path == "/api/plugins":
                added = self.server.project.add_plugin(query.get("name", [""])[0], query.get("file", [""])[0], name, sha256)
                return self.answer(200, {"file": added, "already": added is None})
            elif path == "/api/folders":
                # The upload and the folder are both on the disk for a moment.
                if pipeline.free(self.server.project.root) < os.path.getsize(name) + SPARE:
                    raise Refused({"folder": "there is not enough free disk space for it"})
                return self.answer(200, self.server.project.add_folder(query.get("name", [""])[0], name))
            elif path == "/api/files":
                self.server.project.add_file(query.get("file", [""])[0], name)
            elif path == "/api/icons":
                return self.answer(200, self.server.project.add_icons(query.get("name", [""])[0], name))
            else:
                self.server.project.load(name)
            return self.answer(200, {})
        finally:
            if os.path.exists(name):
                os.unlink(name)

    def state(self):
        project, job = self.server.project, self.server.job
        profile = project.read()
        project_history = history.entries(project.root)
        candidate = project.root / ".studio" / "candidate" / "candidate.json"
        return {
            "builder": builder.version(project.root),
            "profile": profile,
            # Older names for the first settings the page had.
            "branding": profile["branding"], "theme": profile["theme"], "name": profile["name"], "tray": profile["tray"],
            "apps": project.apps(),
            "plugins": project.plugins(),
            "pluginFolders": project.folders(),
            "icons": project.icons(),
            "looks": rules.LOOKS,
            "bundles": rules.BUNDLES,
            "recipes": rules.RECIPES,
            "files": project.files(),
            "desktopPrograms": rules.DESKTOP_PROGRAMS,
            "release": {**packages.locked(project.root)},
            "warnings": project.warnings(),
            "compat": compat.quick(project.root),
            "switched": project.switched()["notices"],
            "history": project_history[:100],
            "custom": custom.state(project.root),
            "building": building.read(project.root),
            "profiles": profiles.entries(project.root),
            "candidate": json.loads(candidate.read_text()) if candidate.is_file() else None,
            "packages": {"state": self.server.index.state(), "error": self.server.index.error},
            "zones": sorted(ZONES),
            "kvm": os.access("/dev/kvm", os.R_OK | os.W_OK),
            "defaultOut": default_out(project.root),
            "job": job.state(),
        }

    def handle_one(self, method):
        if not self.allowed():
            return self.answer(403, {"errors": {"access": "open the address the tool printed"}})
        path = urllib.parse.urlsplit(self.path).path
        query = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
        project, job = self.server.project, self.server.job
        data = b""
        busy = {"errors": {"job": "wait until the running job is finished, or stop it"}}
        if method == "POST" and path in ("/api/payload", "/api/files", "/api/plugins", "/api/folders", "/api/icons", "/api/import"):
            try:
                if job.running():
                    self.close_connection = True
                    return self.answer(409, busy)
                return self.upload(path, query)
            except Refused as error:
                return self.answer(400, {"errors": error.errors})
            except (ValueError, OSError) as error:
                return self.answer(400, {"errors": {"file": str(error)}})
        if method in ("PUT", "POST"):
            data = self.body()
            if data is None:
                self.close_connection = True
                return self.answer(413, {"errors": {"file": "larger than 10 MB"}})
        try:
            if method == "GET" and path == "/":
                return self.answer(200, (HERE / "static" / "index.html").read_bytes(), "text/html; charset=utf-8")
            if method == "GET" and path == "/api/words/nl":
                return self.answer(200, json.loads((HERE / "static" / "nl.json").read_text(encoding="utf-8")))
            if method == "GET" and path == "/api/state":
                return self.answer(200, self.state())
            if method == "GET" and path == "/api/newer":
                return self.answer(200, {"version": self.server.newest.newer()})
            if method == "GET" and path.startswith("/asset/"):
                found = project.asset(path.removeprefix("/asset/"))
                if not found:
                    return self.answer(404, {})
                # An SVG opened by itself must not be able to run script here.
                sandbox = [("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; sandbox")]
                return self.answer(200, found.read_bytes(), TYPES[found.suffix[1:]], sandbox)
            if method == "PUT" and path == "/api/profile":
                project.save(json.loads(data))
                return self.answer(200, {})
            if method == "PUT" and path == "/api/building":
                building.write(project.root, json.loads(data))
                return self.answer(200, {})
            if method in ("POST", "DELETE") and path.startswith("/api/asset/"):
                kind = path.removeprefix("/api/asset/")
                project.set_asset(kind, data) if method == "POST" else project.remove_asset(kind)
                return self.answer(200, {})
            if method == "GET" and path == "/api/job":
                return self.answer(200, job.state())
            if method == "POST" and path == "/api/job/cancel":
                job.cancel()
                return self.answer(200, {})
            if method == "GET" and path == "/api/packages":
                index = self.server.index
                index.prepare()
                return self.answer(200, {"state": index.state(), "error": index.error, "found": index.search(query.get("q", [""])[0])})
            if method == "GET" and path == "/api/settings.zip":
                packed = io.BytesIO()
                share.pack(project.root, packed)
                name = project.read()["branding"]["fileName"]
                return self.answer(200, packed.getvalue(), "application/zip",
                                   [("Content-Disposition", f'attachment; filename="{name}-settings.zip"')])
            if method == "GET" and path == "/api/icons/samples":
                return self.answer(200, project.samples(query.get("set", [""])[0], query.get("theme", [""])[0]))
            if method == "GET" and path.startswith("/api/shots/"):
                return self.shot(path.removeprefix("/api/shots/"))
            if method == "DELETE" and path == "/api/payload":
                project.remove_app(query.get("file", [""])[0])
                return self.answer(200, {})
            if method == "DELETE" and path == "/api/files":
                project.remove_file(query.get("file", [""])[0])
                return self.answer(200, {})
            if method == "POST" and path == "/api/plugins/remove":
                if job.running():
                    return self.answer(409, busy)
                project.remove_plugins(json.loads(data).get("files"))
                return self.answer(200, {})
            if method == "POST" and path in ("/api/folders/remove", "/api/folders/change"):
                if job.running():
                    return self.answer(409, busy)
                asked = json.loads(data)
                if path.endswith("remove"):
                    project.remove_folders(asked.get("files"))
                else:
                    project.change_folders(asked.get("files"), asked.get("target"))
                return self.answer(200, {})
            if method == "POST" and path == "/api/plugins/change":
                if job.running():
                    return self.answer(409, busy)
                asked = json.loads(data)
                project.change_plugins(asked.get("files"), asked.get("set"))
                return self.answer(200, {})
            if path == "/api/custom" and method == "PUT" or path == "/api/custom/allow" and method == "POST" or path.startswith("/api/profiles/") and method == "POST":
                if job.running():
                    return self.answer(409, busy)
                if method == "PUT":
                    project.set_custom(data)
                    return self.answer(200, {})
                asked = json.loads(data)
                name = asked.get("name")
                if path == "/api/custom/allow":
                    project.allow_custom(asked.get("sha256"))
                elif path == "/api/profiles/save":
                    profiles.save(project.root, name, asked.get("replace"))
                elif path == "/api/profiles/open":
                    project.use_profile(name)
                elif path == "/api/profiles/rename":
                    profiles.rename(project.root, name, asked.get("to"))
                elif path == "/api/profiles/delete":
                    profiles.remove(project.root, name)
                else:
                    return self.answer(404, {})
                builder.keep_copy(project.root)
                return self.answer(200, {})
            if method == "POST" and path == "/api/restore":
                if job.running():
                    return self.answer(409, busy)
                project.restore(str(json.loads(data).get("id", "")))
                return self.answer(200, {})
            if method == "POST" and path == "/api/reset":
                if job.running():
                    return self.answer(409, busy)
                project.reset()
                return self.answer(200, {})
            if method == "POST" and path == "/api/compat/fix":
                if job.running():
                    return self.answer(409, busy)
                self.repair(json.loads(data).get("fixes"))
                return self.answer(200, {})
            if method == "POST" and path == "/api/compat/look":
                return self.answer(200, project.look(json.loads(data)))
            if method == "POST" and path in ("/api/compat/undo", "/api/compat/seen"):
                if job.running():
                    return self.answer(409, busy)
                getattr(project, path.rsplit("/", 1)[1])(json.loads(data).get("id"))
                return self.answer(200, {})
            if method == "POST" and path == "/api/check":
                return self.begin("check", self.server.check_command, None)
            if method == "POST" and path == "/api/preview":
                return self.begin("preview", self.server.job_command("preview"), None)
            if method == "POST" and path == "/api/export":
                wanted = json.loads(data)
                out = str(wanted.get("out", ""))
                if not os.path.isabs(out):
                    raise Refused({"out": "give a full folder path, such as /home/you/isos"})
                there = Path(out) / pipeline.iso_name(project.root)
                if not job.running() and wanted.get("replace") is not True and there.exists():
                    # Ask now, and not when the build is done and nobody looks any more.
                    return self.answer(409, {"exists": str(there), "errors": {"out": f"{pipeline.earlier(there)}. Replace it, or give a new version number"}})
                return self.begin("export", self.server.export_command(out, *self.export_options(wanted)), out)
            if method == "POST" and path == "/api/image":
                wanted = json.loads(data)
                out, kind = str(wanted.get("out", "")), wanted.get("kind")
                if not os.path.isabs(out):
                    raise Refused({"out": "give a full folder path, such as /home/you/isos"})
                if kind not in pipeline.IMAGES:
                    raise Refused({"kind": "choose " + ", ".join(pipeline.IMAGES)})
                there = Path(out) / pipeline.image_name(project.root, kind)
                if not job.running() and wanted.get("replace") is not True and there.exists():
                    return self.answer(409, {"exists": str(there), "errors": {"out": f"{pipeline.earlier(there)}. Replace it, or give a new version number"}})
                more = [f"--{name}" for name in ("replace", "anyway", "ask") if wanted.get(name) is True]
                return self.begin("image", self.server.job_command("image", "--kind", kind, "--out", out, *more), out)
            if method == "POST" and path == "/api/update":
                return self.begin("update", self.server.job_command("update", *self.test_option(json.loads(data))), None)
            if method == "POST" and path in ("/api/update/keep", "/api/update/discard"):
                kind = path.rsplit("/", 1)[1]
                return self.begin(kind, self.server.job_command(kind), None)
            if method == "POST" and path == "/api/clean":
                keep = json.loads(data).get("keep", 3)
                if type(keep) is not int or not 0 <= keep <= 100:
                    raise Refused({"keep": "a whole number from 0 to 100"})
                return self.begin("clean", self.server.job_command("clean", "--keep", str(keep), "--yes"), None)
            if method == "GET" and path == "/api/clean":
                keep = int(query.get("keep", ["3"])[0])
                return self.answer(200, {"isos": [{"path": str(f), "bytes": f.stat().st_size} for f in history.old_isos(project.root, keep)]})
            return self.answer(404, {})
        except Refused as error:
            return self.answer(400, {"errors": error.errors})
        except (ValueError, AttributeError) as error:  # bad JSON, or not an object
            return self.answer(400, {"errors": {"request": str(error)}})

    def repair(self, wanted):
        """[{"id": a finding, "fix": which of its fixes}]. The page only names them; the changes are the builder's own."""
        project, job = self.server.project, self.server.job
        known = {one["id"]: one for one in [*job.outcome.get("compat", []), *compat.quick(project.root)]}
        changes = []
        if not isinstance(wanted, list) or not wanted:
            raise Refused({"fix": "nothing to change"})
        for one in wanted:
            fixes = known.get(one.get("id"), {}).get("fixes", [])
            number = one.get("fix")
            if type(number) is not int or not 0 <= number < len(fixes):
                raise Refused({"fix": "this advice is no longer there. Check the settings again"})
            changes += fixes[number]["changes"]
        project.repair(changes)
        job.repaired([one["id"] for one in wanted])

    @staticmethod
    def test_option(wanted):
        test = wanted.get("test", "full")
        if test not in ("full", "quick", "none"):
            raise Refused({"test": "full, quick or none"})
        return ["--test", test]

    def export_options(self, wanted):
        options = self.test_option(wanted)
        return options + [f"--{name}" for name in ("override", "replace", "anyway", "ask") if wanted.get(name) is True]

    def shot(self, name):
        """A screenshot of the last boot test of an image: FOLDER/NAME.png."""
        folder = self.server.project.root / ".studio" / "tests"
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*/[a-z-]+\.png", name) or not (folder / name).is_file():
            return self.answer(404, {})
        return self.answer(200, (folder / name).read_bytes(), "image/png")

    def begin(self, kind, argv, out):
        if self.server.job.running():
            return self.answer(409, {"errors": {"job": "something is already running"}})
        if kind in ("export", "image", "check", "preview") and self.server.project.settle():
            # Never without saying so: the person sees what changed, and starts the build again.
            return self.answer(409, {"switched": True, "errors": {"job": "Some settings could not work together and were switched off. Look at them above, and start again"}})
        if kind in ("export", "image", "check", "preview") and self.server.project.asks("image" if kind == "image" else "iso"):
            return self.answer(409, {"switched": True, "errors": {"job": "Some settings cannot work together. Choose above what to keep, and start again"}})
        self.server.project.track()
        if not self.server.job.start(kind, argv, out):
            return self.answer(409, {"errors": {"job": "something is already running"}})
        return self.answer(202, {})

    def do_GET(self):
        self.handle_one("GET")

    def do_PUT(self):
        self.handle_one("PUT")

    def do_POST(self):
        self.handle_one("POST")

    def do_DELETE(self):
        self.handle_one("DELETE")


def job_command(root, *arguments):
    return [sys.executable, "-u", str(HERE / "pipeline.py"), "--project", str(root), *arguments]


def make_server(root, token, port=8642, check_command=None, export_command=None, job_commands=None):
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.daemon_threads = True
    server.token = token
    server.project = Project(root)
    server.index = packages.Index(root)
    server.newest = builder.Newest(root)
    server.job = Job(Path(root))
    # NixOS found packages that cannot be made: those go out of the list, and the page says so before the next try.
    server.job.ended = lambda: server.job.repaired([one["id"] for one in server.project.settle(server.job.outcome.get("compat", []))])
    server.job_command = job_commands or (lambda *arguments: job_command(root, *arguments))
    server.check_command = check_command or server.job_command("check")
    server.export_command = export_command or (lambda out, *options: server.job_command("export", "--out", out, *options))
    return server


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--port", type=int, default=8642)
    parser.add_argument("--address-file", help="write the address to this file, for the Windows shortcut")
    parser.add_argument("--project", default=str(HERE.parents[1]), help="folder that holds profile.json")
    args = parser.parse_args()
    server = make_server(args.project, secrets.token_urlsafe(18), args.port)
    address = f"http://127.0.0.1:{server.server_address[1]}/?token={server.token}"
    if args.address_file:
        # The address holds the token, so only this user may read it.
        handle = os.open(args.address_file, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(handle, "w") as out:
            out.write(address + "\n")
    print(f"Open in your browser:  {address}")
    print("Press Ctrl+C to stop.", flush=True)

    def stop(*_):
        raise KeyboardInterrupt

    # Closing the window, or stopping the service, must not leave a build running.
    for name in ("SIGTERM", "SIGHUP"):
        signal.signal(getattr(signal, name), stop)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.job.cancel()
        server.server_close()


if __name__ == "__main__":
    main()
