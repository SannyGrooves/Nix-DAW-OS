#!/usr/bin/env python3
"""Plug-ins that are ready to use, without an installer: what they are, and where each kind goes.

    ready.py list FOLDER                 what is in it, as JSON
    ready.py linux FOLDER OUT NAME       put the Linux plug-ins of FOLDER in OUT/lib/vst3, vst, clap, lv2 and ladspa
    ready.py libraries OUT               the libraries that plug-ins in OUT ask for and do not find

Used by the ISO builder (tools/studio), by the build (modules/plugin-folders.nix) and on DAW-OS (plugins.py).
A .vst3, .clap or .dll can be made for any system, so the content decides and not the name."""
import json
import mmap
import os
import shutil
import struct
import subprocess
import sys
from pathlib import Path

from kinds import kind  # next to this file

BUNDLES = (".vst3", ".clap", ".vst", ".component", ".aaxplugin", ".lv2")
WHY = {
    "mac": "for macOS",
    "32": "32-bit",
    "processor": "for another processor",
    "aax": "for Pro Tools",
    "lv2": "a Windows LV2 plug-in, which the bridge cannot use",
    "unknown": "not a plug-in that DAW-OS knows",
}
MAC = (b"\xcf\xfa\xed\xfe", b"\xce\xfa\xed\xfe", b"\xca\xfe\xba\xbe", b"\xca\xfe\xba\xbf")


def exports(data):
    """The names a Windows library offers. An empty set for a damaged file."""
    try:
        head = struct.unpack_from("<I", data, 60)[0]
        sections, optional = struct.unpack_from("<H", data, head + 6)[0], struct.unpack_from("<H", data, head + 20)[0]
        start = head + 24
        table = struct.unpack_from("<I", data, start + (112 if data[start:start + 2] == b"\x0b\x02" else 96))[0]
        parts = [struct.unpack_from("<4I", data, start + optional + 40 * n + 8) for n in range(sections)]

        def place(address):
            for size, begin, packed, offset in parts:
                if begin <= address < begin + max(size, packed):
                    return address - begin + offset
            raise ValueError("outside the file")

        if not table:
            return set()
        table = place(table)
        count, _, names = struct.unpack_from("<3I", data, table + 24)
        found = set()
        for n in range(min(count, 10000)):
            name = place(struct.unpack_from("<I", data, place(names) + 4 * n)[0])
            found.add(bytes(data[name:data.find(b"\0", name, name + 512)]))
        return found
    except (struct.error, ValueError, IndexError):
        return set()


def binary(path):
    """(system, plug-in formats the file itself shows) for a program file, or (None, ()).

    The system is "linux", "windows", or a reason from WHY."""
    try:
        with open(path, "rb") as file:
            start = file.read(64)
            if start[:4] == b"\x7fELF" and len(start) >= 20:
                if start[4] != 2:
                    return "32", ()
                if struct.unpack_from("<H", start, 18)[0] != 62:
                    return "processor", ()
                with mmap.mmap(file.fileno(), 0, access=mmap.ACCESS_READ) as data:
                    return "linux", tuple(form for form, name in (("vst", b"\0VSTPluginMain\0"), ("ladspa", b"\0ladspa_descriptor\0")) if data.find(name) >= 0)
            if start[:2] == b"MZ" and len(start) == 64:
                with mmap.mmap(file.fileno(), 0, access=mmap.ACCESS_READ) as data:
                    head = struct.unpack_from("<I", data, 60)[0]
                    if data[head:head + 4] != b"PE\0\0":
                        return None, ()
                    machine = struct.unpack_from("<H", data, head + 4)[0]
                    form = ("vst",) if exports(data) & {b"VSTPluginMain", b"main"} else ()
                    return {0x8664: "windows", 0x14c: "32"}.get(machine, "processor"), form
            if start[:4] in MAC:
                return "mac", ()
    except (OSError, struct.error, ValueError):
        pass
    return None, ()


def inside(folder):
    """The systems that a folder with a plug-in in it (a bundle) is for."""
    ending = folder.suffix.lower()
    if ending == ".aaxplugin":
        return {"aax"}
    contents = folder / "Contents"
    if ending == ".lv2":
        systems = {system for path in folder.rglob("*") if path.suffix.lower() in (".so", ".dll", ".dylib") and path.is_file() for system in [binary(path)[0]] if system}
        if "linux" in systems or not systems and (folder / "manifest.ttl").is_file():
            return {"linux"}  # without a program it holds presets
        return {"lv2" if system == "windows" else system for system in systems} or {"unknown"}
    systems = set()
    if ending == ".vst3":
        for path in contents.glob("*/*"):
            if path.is_file() and path.suffix.lower() in (".so", ".vst3") and path.parent.name.lower() != "macos":
                systems.add(binary(path)[0])
    if (contents / "MacOS").is_dir():
        systems.add("mac")
    return systems - {None} or {"unknown"}


def look(folder):
    """What is in a folder: {"plugins": [...], "skipped": [...], "installers": [...]}, with paths inside it."""
    folder = Path(folder)
    found = {"plugins": [], "skipped": [], "installers": []}

    def add(path, form, systems):
        good = sorted(systems & {"linux", "windows"})
        entry = {"path": path.relative_to(folder).as_posix(), "name": path.stem}
        if good:
            found["plugins"].append({**entry, "format": form, "systems": good})
        else:
            found["skipped"].append({**entry, "name": path.name, "why": next(why for why in WHY if why in systems)})

    for base, folders, files in os.walk(folder):
        base = Path(base)
        folders.sort()
        for name in list(folders):
            path = base / name
            ending = path.suffix.lower()
            if name == "__MACOSX":
                folders.remove(name)
            elif ending == ".lv2" or ending in BUNDLES and (path / "Contents").is_dir():
                folders.remove(name)
                add(path, ending[1:], inside(path))
        for name in sorted(files):
            path = base / name
            ending = path.suffix.lower()
            if ending in (".exe", ".msi"):
                if kind(path) not in (None, "other"):
                    found["installers"].append(path.relative_to(folder).as_posix())
            elif ending in (".vst3", ".clap", ".vst", ".component", ".aaxplugin"):
                system = binary(path)[0]
                good = ending in (".vst3", ".clap")
                add(path, ending[1:], {system if system and (good or system not in ("linux", "windows")) else "unknown"})
            elif ending in (".dll", ".so"):
                system, forms = binary(path)
                for form in forms:
                    add(path, form, {system})
    return found


def unwanted(folder):
    """What the ISO does not need: plug-ins for another system, and installers, which have a list of their own."""
    found = look(folder)
    return [entry["path"] for entry in found["skipped"]] + found["installers"]


def layout(folder, system):
    """Which parts of the folder go where: [(format, path in the folder, [paths that stay behind])].

    A plug-in that is one file can need what is next to it, so its whole folder goes along. A bundle
    has everything inside itself."""
    folder, found = Path(folder), look(folder)
    listed = found["plugins"]
    out = [Path(entry["path"]) for entry in found["skipped"]] + [Path(path) for path in found["installers"]]
    places = []
    for form in ("vst3", "vst", "clap", "lv2", "ladspa"):
        mine = [Path(entry["path"]) for entry in listed if entry["format"] == form and system in entry["systems"]]
        if form in ("lv2", "ladspa"):  # programs do not look for these in folders inside the folder
            places += [(form, path, []) for path in mine]
            continue
        tops = sorted({path if (folder / path).is_dir() else path.parent for path in mine})
        tops = [top for top in tops if not any(other in top.parents for other in tops)]
        others = out + [Path(entry["path"]) for entry in listed if Path(entry["path"]) not in mine]
        places += [(form, top, [path for path in others if top in path.parents]) for top in tops]
    return places


def files(folder, top, behind):
    """Every file of one place, as paths in the folder."""
    if (folder / top).is_file():
        yield top
        return
    behind = set(behind)
    for base, folders, names in os.walk(folder / top):
        base = Path(base).relative_to(folder)
        folders[:] = sorted(name for name in folders if base / name not in behind and name != "__MACOSX")
        yield from (base / name for name in sorted(names) if base / name not in behind)


def linux(folder, out, name):
    """Programs are copied, because the build changes them. The rest are links to the folder itself."""
    folder, out = Path(folder), Path(out)
    for form, top, behind in layout(folder, "linux"):
        for path in files(folder, top, behind):
            if form == "ladspa":
                inner = Path(path.name)
            elif form == "lv2":
                inner = path.relative_to(top.parent)
            else:
                inner = Path(name) / path
            alone = form == "vst3" and (folder / path).is_file() and path.suffix.lower() == ".vst3" and binary(folder / path)[0] == "linux"
            if alone:  # Linux programs only take a .vst3 that is a folder
                inner = inner / "Contents/x86_64-linux" / f"{path.stem}.so"
            target = out / "lib" / form / inner
            if target.exists() or target.is_symlink():
                print(f"{path}: there is another one with this name, so this one stays out.", flush=True)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            if binary(folder / path)[0] == "linux":
                shutil.copyfile(folder / path, target)
                target.chmod(0o755)
            else:
                target.symlink_to((folder / path).absolute())


def libraries(out):
    """{plug-in file: [libraries it does not find]}, from what the system's own loader says."""
    lost = {}
    for path in sorted(Path(out).rglob("*")):
        if path.is_file() and not path.is_symlink() and binary(path)[0] == "linux":
            said = subprocess.run(["ldd", str(path)], capture_output=True, text=True, check=False).stdout
            names = sorted({line.split()[0] for line in said.splitlines() if line.strip().endswith("not found") and "=>" in line})
            if names:
                lost[path.name] = names
    return lost


if __name__ == "__main__":
    if sys.argv[1:2] == ["list"] and len(sys.argv) == 3:
        print(json.dumps(look(sys.argv[2]), indent=2))
    elif sys.argv[1:2] == ["linux"] and len(sys.argv) == 5:
        linux(*sys.argv[2:])
    elif sys.argv[1:2] == ["libraries"] and len(sys.argv) == 3:
        print(json.dumps(libraries(sys.argv[2])))
    else:
        sys.exit(__doc__)
