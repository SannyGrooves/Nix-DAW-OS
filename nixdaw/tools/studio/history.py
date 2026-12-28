"""What was built, and with which settings: .studio/history/, one folder for each entry."""
import datetime
import json
import os
import re
import shutil
from pathlib import Path

import custom
import rules

ENTRY = re.compile(r"[0-9]{8}-[0-9]{6}(-[0-9]+)?")
FILES = ("profile.json", "flake.lock")


def folder(project):
    return Path(project) / ".studio" / "history"


def add(project, kind, details, **more):
    base = folder(project)
    base.mkdir(parents=True, exist_ok=True)
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    name, count = stamp, 1
    while (base / name).exists():
        count += 1
        name = f"{stamp}-{count}"
    target = base / name
    target.mkdir()
    for file in FILES:
        if (Path(project) / file).is_file():
            shutil.copy(Path(project) / file, target / file)
    if custom.path(project).is_file():
        shutil.copy(custom.path(project), target / custom.NAME)
    entry = {"id": name, "kind": kind, "when": datetime.datetime.now().astimezone().isoformat(timespec="seconds"), **more, "details": details}
    (target / "entry.json").write_text(json.dumps(entry, indent=2, ensure_ascii=False))
    return name


def entries(project):
    found = []
    if folder(project).is_dir():
        for path in sorted(folder(project).iterdir(), reverse=True):
            try:
                entry = json.loads((path / "entry.json").read_text())
            except (OSError, ValueError):
                continue
            details = entry.get("details", {})
            iso = Path(entry["folder"]) / details["iso"] if entry.get("folder") and details.get("iso") else None
            found.append({
                "id": path.name, "kind": entry.get("kind"), "when": entry.get("when"),
                "iso": str(iso) if iso else None, "present": bool(iso and iso.is_file()),
                "bytes": details.get("bytes"), "sha256": details.get("sha256"),
                "nixpkgs": details.get("nixpkgs"), "test": details.get("test"),
            })
    return found


def restore(project, name):
    """Bring back profile.json, flake.lock and custom.nix. What they replace goes into the history first."""
    source = folder(project) / name
    if not ENTRY.fullmatch(name) or not source.is_dir():
        raise rules.Refused({"id": "no such entry"})
    profile = json.loads((source / "profile.json").read_text())
    errors = rules.values(profile)
    if errors:
        raise rules.Refused(errors)
    missing = [app["file"] for app in profile.get("apps", []) if not (Path(project) / "payload" / app["file"]).is_file()]
    missing += [p["file"] for p in profile.get("plugins", []) if not (Path(project) / "payload" / "plugins" / p["file"]).is_file()]
    missing += [p["file"] for p in profile.get("pluginFolders", []) if not (Path(project) / "payload" / "plugins" / p["file"]).is_dir()]
    if profile.get("icons", {}).get("set") == "import" and not (Path(project) / "payload/icons/icons.zip").is_file():
        missing.append("the imported icons")
    missing += [profile["branding"][kind] for kind in ("logo", "wallpaper", "bootImage")
                if profile.get("branding", {}).get(kind) and not (Path(project) / "branding" / profile["branding"][kind]).is_file()]
    if profile.get("customModule") and not (source / custom.NAME).is_file():
        missing.append(custom.NAME)
    if missing:
        raise rules.Refused({"files": "these files are gone, add them again first: " + ", ".join(missing)})
    add(project, "before restore", {})
    for file in FILES:
        if (source / file).is_file():
            temporary = Path(project) / f".{file}.part"
            shutil.copy(source / file, temporary)
            os.replace(temporary, Path(project) / file)
    if (source / custom.NAME).is_file():
        custom.path(project).parent.mkdir(exist_ok=True)
        shutil.copy(source / custom.NAME, custom.path(project))
        if profile.get("customModule"):  # it was in use then, so it was allowed
            custom.allow(project, custom.state(project)["sha256"])


def old_isos(project, keep):
    """Exported ISO files after the newest `keep`. Only files this tool wrote and still knows."""
    seen, files = set(), []
    for entry in entries(project):
        if entry["kind"] == "export" and entry["present"] and entry["iso"] not in seen:
            seen.add(entry["iso"])
            path = Path(entry["iso"])
            if path.stat().st_size == entry["bytes"]:
                files.append(path)
    return files[max(0, keep):]
