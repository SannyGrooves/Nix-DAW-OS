#!/usr/bin/env python3
"""Install Windows music plug-ins from .exe and .msi files, one after another.

    nixdaw-plugins list                        what is on this image, as JSON
    nixdaw-plugins install [FILE...] [--all]   run installers and make the plug-ins known
        --for linux      for Linux music programs, through yabridge (the default when it is there)
        --for windows    for Windows music programs that run in Wine
        --ask            show every installer's own windows instead of its standard choices
    nixdaw-plugins sync                        only make installed plug-ins known to yabridge
"""
import argparse
import datetime
import json
import mmap
import os
import shutil
import signal
import subprocess
import sys
import tempfile
from pathlib import Path

IMAGE = Path(os.environ.get("NIXDAW_PLUGINS", "/etc/nixdaw/plugins"))
# Where Windows installers put plug-ins, below drive_c.
PLACES = [
    "Program Files/Common Files/VST3", "Program Files/Common Files/CLAP", "Program Files/Common Files/VST2", "Program Files/Common Files/VST",
    "Program Files/VstPlugins", "Program Files/VSTPlugins", "Program Files/Steinberg/VstPlugins", "Program Files/Steinberg/VSTPlugins",
]
QUIET = {"inno": ["/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/SP-"], "nsis": ["/S"]}
WORDS = {"msi": "Windows Installer", "inno": "Inno Setup", "nsis": "NSIS", "other": "unknown kind"}


def kind(path):
    """The program that made the installer. It decides how to install without questions."""
    with open(path, "rb") as file:
        start = file.read(8)
        if start == b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1":
            return "msi"
        if start[:2] != b"MZ":
            return None
        with mmap.mmap(file.fileno(), 0, access=mmap.ACCESS_READ) as data:
            if data.find(b"\xef\xbe\xad\xdeNullsoftInst") >= 0:
                return "nsis"
            if data.find(b"Inno Setup Setup Data") >= 0 or data.find(b"JR.Inno.Setup") >= 0:
                return "inno"
    return "other"


def prefix(target):
    if target == "linux":
        return Path(os.environ.get("NIXDAW_VST_PREFIX", Path.home() / ".wine-vst"))
    return Path(os.environ.get("WINEPREFIX", Path.home() / ".wine"))


def has_yabridge():
    return bool(shutil.which("yabridgectl") and shutil.which("wine-vst"))


def folders(target):
    found = {}
    for place in PLACES:
        path = prefix(target) / "drive_c" / place
        if path.is_dir():
            found.setdefault(os.stat(path).st_ino, path)  # one folder under two spellings counts once
    return list(found.values())


def plugins(target):
    """The plug-ins that are installed now. A .vst3 can be a file or a folder."""
    found = set()
    for folder in folders(target):
        for path in folder.rglob("*"):
            kinds = (".vst3", ".clap") if "Common Files" in str(folder) and folder.name not in ("VST2", "VST") else (".dll",)
            if path.suffix.lower() in kinds and not any(p.suffix.lower() == ".vst3" for p in path.relative_to(folder).parents):
                found.add(path)
    return found


def notes_file():
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "nixdaw" / "plugins.json"


def notes():
    try:
        return json.loads(notes_file().read_text())
    except (OSError, ValueError):
        return {}


def note(path, target, ok):
    file = notes_file()
    file.parent.mkdir(parents=True, exist_ok=True)
    data = notes()
    data[f"{target}:{path.name}"] = {"when": datetime.datetime.now().isoformat(timespec="minutes"), "ok": ok}
    temporary = file.with_name(file.name + ".part")
    temporary.write_text(json.dumps(data, indent=2) + "\n")
    temporary.replace(file)


def on_image():
    """The installers on this image. names.json holds the names given in the ISO builder."""
    try:
        listed = json.loads((IMAGE / "names.json").read_text())
    except (OSError, ValueError):
        return []
    return [{"name": entry["name"], "path": str(IMAGE / entry["file"])} for entry in listed]


def command(path, sort, quiet):
    windows = "Z:" + str(path).replace("/", "\\")
    if sort == "msi":
        return ["msiexec", "/i", windows, *(["/qn", "/norestart"] if quiet else [])]
    return [str(path), *(QUIET.get(sort, []) if quiet else [])]


def run(argv, environment, output=subprocess.DEVNULL, limit=None):
    """Run a program in its own group, so that Skip stops everything it started."""
    process = subprocess.Popen(argv, env=environment, start_new_session=True,
                               stdin=subprocess.DEVNULL, stdout=output, stderr=output)

    def end():
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass

    def stop(*_):
        end()
        raise SystemExit(143)

    earlier = {name: signal.signal(name, stop) for name in (signal.SIGTERM, signal.SIGINT)}
    try:
        return process.wait(limit)
    except subprocess.TimeoutExpired:
        end()
        return process.wait()
    finally:
        for name, handler in earlier.items():
            signal.signal(name, handler)


def prepare(target):
    """Make the Windows folder first, without its questions about .NET and web pages."""
    if not (prefix(target) / "drive_c/windows/system32").is_dir():
        print("Making the Windows folder. This takes a minute.", flush=True)
        quiet = {**os.environ, "WINEDLLOVERRIDES": "mscoree,mshtml=", "WINEDEBUG": "-all"}
        run([loader(target), "wineboot", "--init"], quiet)


def loader(target):
    return "wine-vst" if target == "linux" else "nixdaw-wine"


def install(path, target, quiet):
    path = Path(path).absolute()
    if not path.is_file():
        print(f"{path.name}: the file is not there.", flush=True)
        return False
    sort = kind(path)
    if sort is None:
        print(f"{path.name}: this is not a Windows installer.", flush=True)
        return False
    prepare(target)
    before = plugins(target)
    windows = not quiet or sort == "other"
    print(f"{path.name}: installing ({WORDS[sort]}).{' Follow its window.' if windows else ''}", flush=True)
    code = run([loader(target), *command(path, sort, quiet)], {**os.environ, "WINEDEBUG": "-all"})
    ok = code == 0 or (sort == "msi" and code == 3010 & 255)  # 3010: done, wants a restart
    new = sorted({p.stem for p in plugins(target) - before})
    if not ok:
        print(f"{path.name}: the installer stopped with code {code}." + ("" if windows else " Try again with its own windows."), flush=True)
    elif new:
        print(f"{path.name}: installed. New: {', '.join(new)}.", flush=True)
    else:
        print(f"{path.name}: the installer finished, but no new 64-bit plug-in was found.", flush=True)
    note(path, target, ok)
    return ok


def sync(target):
    """Tell yabridge about the plug-ins, so that Linux programs find them."""
    if target != "linux" or not has_yabridge():
        return True
    for folder in folders(target):
        subprocess.run(["yabridgectl", "add", str(folder)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
        # Wine keeps Windows directory links in .REPARSE_POINT, with a link to the whole Wine
        # folder in it. yabridgectl follows links, so it would search the entire disk.
        for path in folder.rglob(".REPARSE_POINT"):
            subprocess.run(["yabridgectl", "blacklist", "add", str(path)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
    # A file and not a pipe: Wine's server starts here and would keep a pipe open.
    with tempfile.TemporaryFile("w+") as output:
        code = run(["yabridgectl", "sync"], None, output, 300)
        output.seek(0)
        print(output.read().strip(), flush=True)
    return code == 0


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("list")
    for name in ("install", "sync"):
        sub = commands.add_parser(name)
        sub.add_argument("--for", dest="target", choices=("linux", "windows"), default="linux" if has_yabridge() else "windows")
        if name == "install":
            sub.add_argument("files", nargs="*")
            sub.add_argument("--all", action="store_true", help="everything on this image")
            sub.add_argument("--ask", action="store_true")
            sub.add_argument("--no-sync", action="store_true", help="the window syncs once, at the end")
    args = parser.parse_args()
    if args.command == "list":
        known = notes()
        for entry in (found := on_image()):
            name = Path(entry["path"]).name
            entry["installed"] = [t for t in ("linux", "windows") if known.get(f"{t}:{name}", {}).get("ok")]
        print(json.dumps({"yabridge": has_yabridge(), "installers": found}))
        return 0
    if args.command == "sync":
        return 0 if sync(args.target) else 1
    files = [e["path"] for e in on_image()] * args.all + args.files
    if not files:
        parser.error("name the installers, or use --all")
    failed = [Path(f).name for f in files if not install(f, args.target, not args.ask)]
    synced = args.no_sync or sync(args.target)
    if len(files) > 1:
        print(f"{len(files) - len(failed)} of {len(files)} installed." + (f" Not installed: {', '.join(failed)}." if failed else ""))
    return 0 if synced and not failed else 1


if __name__ == "__main__":
    sys.exit(main())
